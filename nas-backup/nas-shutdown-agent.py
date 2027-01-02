#!/usr/bin/env python3
"""Root-only OMV agent: secure shutdown requests and RTC-based NAS schedules."""
import calendar
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from datetime import date, datetime, time as dtime, timedelta

ENDPOINT = os.environ.get("NAS_SHUTDOWN_URL", "").strip()
TOKEN = os.environ.get("NAS_BACKUP_TOKEN", "").strip()
INTERVAL = max(15, int(os.environ.get("NAS_SHUTDOWN_POLL_SECONDS", "30")))
last_alarm = None
last_status = None
alarm_clear_logged = False
connection_logged = False


def log(message):
    print(f"[{datetime.now().astimezone().isoformat(timespec='seconds')}] {message}", flush=True)


def run(command):
    return subprocess.run(command, check=True, capture_output=True, text=True, timeout=20)


def parse_schedule(raw):
    if not raw or raw.get("enabled") is not True:
        return None
    mode = raw.get("mode")
    start_text = str(raw.get("start_time", "08:00"))[:5]
    stop_text = str(raw.get("shutdown_time", "23:00"))[:5]
    try:
        start_t = dtime.fromisoformat(start_text)
        stop_t = dtime.fromisoformat(stop_text)
        if mode == "once":
            first = date.fromisoformat(str(raw["start_date"])[:10])
        elif mode == "daily":
            first = date.today()
        elif mode == "weekly":
            weekday = int(raw["weekday"])
            if not 0 <= weekday <= 6:
                return None
            first = date.today()
        elif mode == "monthly":
            day = int(raw["month_day"])
            if not 1 <= day <= 31:
                return None
            first = date.today()
        else:
            return None
        return {"mode": mode, "start_t": start_t, "stop_t": stop_t,
                "first": first, "weekday": int(raw.get("weekday") or 0),
                "month_day": int(raw.get("month_day") or 1)}
    except (ValueError, KeyError, TypeError):
        log("Programmation NAS invalide : vérifie ses paramètres dans Mon NAS.")
        return None


def month_dates(first, month_day, count=15):
    year, month = first.year, first.month
    for _ in range(count):
        day = min(month_day, calendar.monthrange(year, month)[1])
        yield date(year, month, day)
        month += 1
        if month == 13:
            year += 1
            month = 1


def schedule_cycles(schedule, now):
    if not schedule:
        return []
    mode = schedule["mode"]
    if mode == "once":
        dates = [schedule["first"]]
    elif mode == "daily":
        base = now.date() - timedelta(days=1)
        dates = [base + timedelta(days=i) for i in range(380)]
    elif mode == "weekly":
        base = now.date() - timedelta(days=7)
        dates = [base + timedelta(days=i) for i in range(380)
                 if (base + timedelta(days=i)).weekday() == schedule["weekday"]]
    else:
        first_month = date(now.year, now.month, 1)
        dates = list(month_dates(first_month, schedule["month_day"], 15))
        prev_month = first_month - timedelta(days=1)
        prev_day = min(schedule["month_day"], calendar.monthrange(prev_month.year, prev_month.month)[1])
        dates.insert(0, date(prev_month.year, prev_month.month, prev_day))
    cycles = []
    for day in dates:
        if mode == "once" and day != schedule["first"]:
            continue
        start = datetime.combine(day, schedule["start_t"]).astimezone()
        stop_day = day + timedelta(days=1) if schedule["stop_t"] <= schedule["start_t"] else day
        stop = datetime.combine(stop_day, schedule["stop_t"]).astimezone()
        cycles.append((start, stop))
    return sorted(cycles, key=lambda pair: pair[0])


def next_events(raw):
    schedule = parse_schedule(raw)
    if not schedule:
        return None, None
    now = datetime.now().astimezone()
    cycles = schedule_cycles(schedule, now)
    future_starts = [start for start, _ in cycles if start > now]
    active_or_future_stops = [stop for start, stop in cycles if stop > now]
    just_passed_stops = [stop for start, stop in cycles if start <= now and timedelta(0) <= now - stop <= timedelta(minutes=5)]
    next_start = min(future_starts) if future_starts else None
    next_stop = min(just_passed_stops) if just_passed_stops else (min(active_or_future_stops) if active_or_future_stops else None)
    return next_start, next_stop


def set_alarm(epoch):
    global last_alarm, alarm_clear_logged
    if epoch == last_alarm:
        return True
    command = shutil.which("rtcwake") or "/usr/sbin/rtcwake"
    try:
        run([command, "-m", "no", "-t", str(epoch)])
        last_alarm = epoch
        alarm_clear_logged = False
        log("Réveil RTC confirmé pour " + datetime.fromtimestamp(epoch).astimezone().strftime("%d/%m/%Y à %H:%M"))
        return True
    except Exception as error:
        log(f"Impossible de programmer le réveil RTC : {error}")
        return False


def clear_alarm():
    global last_alarm, alarm_clear_logged
    command = shutil.which("rtcwake") or "/usr/sbin/rtcwake"
    try:
        run([command, "-m", "disable"])
        last_alarm = None
        if not alarm_clear_logged:
            log("Réveil RTC désactivé : aucune alarme de démarrage n'est actuellement programmée.")
            alarm_clear_logged = True
    except Exception as error:
        log(f"Impossible d'effacer l'ancien réveil RTC : {error}")


def power_off(next_start, reason):
    command = shutil.which("rtcwake") or "/usr/sbin/rtcwake"
    if next_start:
        epoch = int(next_start.timestamp())
        try:
            log(f"{reason} Prochain démarrage prévu : {next_start.strftime('%d/%m/%Y à %H:%M')}.")
            run([command, "-m", "off", "-t", str(epoch)])
            return
        except Exception as error:
            log(f"Échec du réveil/arrêt RTC : {error}. Arrêt annulé pour éviter de perdre le prochain démarrage.")
            return
    log(f"{reason} Aucun prochain démarrage programmé : arrêt normal.")
    try:
        run([command, "-m", "disable"])
    except Exception:
        pass
    subprocess.run([shutil.which("poweroff") or "/usr/sbin/poweroff"], check=True)


def fetch():
    request = urllib.request.Request(
        ENDPOINT,
        headers={"x-nas-backup-token": TOKEN, "Accept": "application/json"},
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def check():
    global last_status, connection_logged
    payload = fetch()
    if not connection_logged:
        log("Connexion à Supabase OK : récupération des commandes et de la programmation réussie.")
        connection_logged = True
    schedule = payload.get("schedule")
    next_start, next_stop = next_events(schedule)

    if schedule and schedule.get("enabled") is True:
        description = (
            f"Programmation active ({schedule.get('mode', 'inconnue')}) : "
            f"allumage {str(schedule.get('start_time', '08:00'))[:5]}, "
            f"arrêt {str(schedule.get('shutdown_time', '23:00'))[:5]}"
        )
        if schedule.get("mode") == "weekly":
            description += f", jour de semaine {schedule.get('weekday')}"
        elif schedule.get("mode") == "monthly":
            description += f", jour du mois {schedule.get('month_day')}"
        elif schedule.get("mode") == "once":
            description += f", date {schedule.get('start_date')}"
        description += (
            f". Prochain allumage : {next_start.strftime('%d/%m/%Y à %H:%M') if next_start else 'aucun'}"
            f" ; prochain arrêt : {next_stop.strftime('%d/%m/%Y à %H:%M') if next_stop else 'aucun'}."
        )
        status = json.dumps(schedule, sort_keys=True, ensure_ascii=False)
    else:
        description = "Aucune programmation automatique active dans Supabase."
        status = "disabled"
    if status != last_status:
        log(description)
        last_status = status

    if next_start:
        set_alarm(int(next_start.timestamp()))
    else:
        clear_alarm()

    if payload.get("shutdown") is True and payload.get("request_id"):
        power_off(next_start, f"Arrêt manuel sécurisé confirmé (référence {payload['request_id']}).")
        return

    if next_stop and datetime.now().astimezone() >= next_stop:
        # Recompute after the stop boundary so the RTC receives the following cycle.
        later_starts = []
        if schedule and schedule.get("enabled") is True:
            future_start, _ = next_events(schedule)
            if future_start and future_start > datetime.now().astimezone():
                later_starts.append(future_start)
        power_off(min(later_starts) if later_starts else None, "Heure d'arrêt programmée atteinte.")


def main():
    global connection_logged
    if not ENDPOINT or not TOKEN:
        raise SystemExit("NAS_SHUTDOWN_URL ou NAS_BACKUP_TOKEN absent.")
    log(f"Agent NAS démarré. Vérification toutes les {INTERVAL} secondes.")
    while True:
        try:
            check()
        except urllib.error.HTTPError as error:
            connection_logged = False
            log(f"Erreur HTTP {error.code} pendant la vérification auprès de Supabase.")
        except Exception as error:
            connection_logged = False
            log(f"Vérification impossible : {error}")
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
