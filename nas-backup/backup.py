#!/usr/bin/env python3
"""Pull Supabase app backups to the NAS. No third-party Python packages required."""
import hashlib
import json
import os
import shutil
import sys
import time
import threading
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ENDPOINT = os.environ.get("SUPABASE_FUNCTION_URL", "").strip()
STATUS_ENDPOINT = os.environ.get("NAS_STATUS_URL", "").strip()
TOKEN = os.environ.get("NAS_BACKUP_TOKEN", "").strip()
INTERVAL = max(60, int(os.environ.get("BACKUP_INTERVAL_SECONDS", "300")))
RETENTION_DAYS = max(7, int(os.environ.get("BACKUP_RETENTION_DAYS", "90")))
UPDATE_STATUS = {"state": "waiting", "last_check_at": None, "message": "Contrôle en attente"}
METRICS_INTERVAL = max(3, int(os.environ.get("METRICS_INTERVAL_SECONDS", "5")))
BACKUP_DIR = Path("/backups")
UPDATE_STATE_DIR = BACKUP_DIR / ".nas-app-backups"
CANDIDATE_PATH = UPDATE_STATE_DIR / "candidate.py"
REJECTED_PATH = UPDATE_STATE_DIR / "rejected.sha256"
CURRENT_SOURCE_PATH = Path(__file__)
CANDIDATE_FAILURES = 0
MAX_CANDIDATE_FAILURES = 3
EXPECTED_TABLES = {"budget_backups", "maison_backups", "quotidien_backups", "auto_backups"}

def log(message):
    print(f"[{datetime.now().astimezone().isoformat(timespec='seconds')}] {message}", flush=True)

def atomic_write(path: Path, content: bytes):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_bytes(content)
    os.replace(temp, path)

def fetch_backup() -> bytes:
    request = urllib.request.Request(
        ENDPOINT,
        headers={"x-nas-backup-token": TOKEN, "Accept": "application/json"},
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        if response.status != 200:
            raise RuntimeError(f"Supabase a répondu HTTP {response.status}")
        raw = response.read()
    payload = json.loads(raw.decode("utf-8"))
    if payload.get("format_version") != 1:
        raise RuntimeError("Format de sauvegarde inattendu : aucun fichier écrit")
    current = payload.get("current")
    if not isinstance(current, dict) or not EXPECTED_TABLES.issubset(current.keys()):
        raise RuntimeError("Une ou plusieurs sauvegardes principales manquent : aucun fichier écrit")
    secondary = payload.get("secondary")
    if not isinstance(secondary, dict):
        raise RuntimeError("Les sauvegardes du second projet Supabase sont absentes : aucun fichier écrit")
    if not isinstance(secondary.get("entretien_auto_backups"), list) or not isinstance(secondary.get("invoices"), list):
        raise RuntimeError("Les données Entretien Auto ou Factures sont incomplètes : aucun fichier écrit")
    # Normalize JSON for stable hashes and readable recovery files.
    return (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

def save_snapshot(content: bytes):
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(content).hexdigest()
    latest = BACKUP_DIR / "latest.json"
    previous_hash = ""
    if latest.exists():
        previous_hash = hashlib.sha256(latest.read_bytes()).hexdigest()

    atomic_write(latest, content)
    if digest != previous_hash:
        stamp = datetime.now().astimezone().strftime("%Y-%m-%d_%H-%M-%S")
        snapshot = BACKUP_DIR / f"applications_{stamp}.json"
        atomic_write(snapshot, content)
        log(f"Nouvelle sauvegarde enregistrée : {snapshot.name}")
    else:
        log("Aucun changement : latest.json est à jour.")

    cutoff = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)
    removed = 0
    for path in BACKUP_DIR.glob("applications_*.json"):
        try:
            modified = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
            if modified < cutoff:
                path.unlink()
                removed += 1
        except FileNotFoundError:
            pass
    if removed:
        log(f"Anciennes archives supprimées : {removed}")

def collect_host_metrics():
    """Read host CPU, memory, uptime and thermal sensors when /proc and /sys are mounted read-only."""
    proc = Path("/host/proc")
    sysfs = Path("/host/sys")
    stat_file = proc / "stat"
    if not stat_file.is_file():
        return {
            "available": False,
            "reason": "host_proc_not_mounted",
            "checked_proc_path": str(stat_file),
            "sysfs_available": (sysfs / "class").is_dir(),
        }

    def cpu_snapshot():
        for line in stat_file.read_text().splitlines():
            if line.startswith("cpu "):
                values = [int(value) for value in line.split()[1:]]
                idle = values[3] + (values[4] if len(values) > 4 else 0)
                return sum(values), idle
        raise RuntimeError("Compteur CPU hôte indisponible")

    first_total, first_idle = cpu_snapshot()
    time.sleep(0.25)
    second_total, second_idle = cpu_snapshot()
    delta_total = max(0, second_total - first_total)
    delta_idle = max(0, second_idle - first_idle)
    cpu_percent = round(max(0, min(100, (delta_total - delta_idle) / delta_total * 100)), 1) if delta_total else None

    memory = {}
    meminfo = proc / "meminfo"
    if meminfo.exists():
        for line in meminfo.read_text().splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0].rstrip(":") in {"MemTotal", "MemAvailable"}:
                memory[parts[0].rstrip(":")] = int(parts[1]) * 1024
    mem_total = memory.get("MemTotal")
    mem_available = memory.get("MemAvailable")
    uptime = None
    uptime_file = proc / "uptime"
    if uptime_file.exists():
        uptime = int(float(uptime_file.read_text().split()[0]))
    load = None
    load_file = proc / "loadavg"
    if load_file.exists():
        load = round(float(load_file.read_text().split()[0]), 2)

    temperatures = []
    def add_temperature(label, raw):
        try:
            value = float(raw.strip())
            if value > 1000:
                value /= 1000
            if -10 <= value <= 150:
                item = {"label": str(label)[:48], "celsius": round(value, 1)}
                if item not in temperatures:
                    temperatures.append(item)
        except (ValueError, TypeError):
            pass

    thermal = sysfs / "class" / "thermal"
    for temp_file in sorted(thermal.glob("thermal_zone*/temp")):
        zone = temp_file.parent
        label_file = zone / "type"
        label = label_file.read_text().strip() if label_file.exists() else zone.name
        add_temperature(label, temp_file.read_text())

    hwmon = sysfs / "class" / "hwmon"
    for temp_file in sorted(hwmon.glob("hwmon*/temp*_input")):
        label_file = temp_file.with_name(temp_file.name.replace("_input", "_label"))
        label = label_file.read_text().strip() if label_file.exists() else temp_file.parent.name
        add_temperature(label, temp_file.read_text())

    return {
        "available": True,
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "proc_source": str(proc),
        "sysfs_available": (sysfs / "class").is_dir(),
        "cpu_percent": cpu_percent,
        "memory_total_bytes": mem_total,
        "memory_available_bytes": mem_available,
        "memory_used_bytes": max(0, mem_total - mem_available) if mem_total is not None and mem_available is not None else None,
        "load_1m": load,
        "uptime_seconds": uptime,
        "temperatures": temperatures,
    }

def collect_disk_metrics():
    """Read physical block devices and SMART health/temperature without modifying them."""
    import subprocess
    root = Path("/host/sys/block")
    devices = Path("/host/dev")
    disks = []
    if not root.is_dir():
        return {"available": False, "reason": "host_sys_block_not_mounted", "items": []}
    for entry in sorted(root.iterdir()):
        name = entry.name
        if name.startswith(("loop", "ram", "dm-", "md")):
            continue
        # Ignore virtual devices; physical SATA/SAS/NVMe/MMC expose a device link.
        if not (entry / "device").exists() and not name.startswith(("nvme", "mmcblk")):
            continue
        try:
            sectors = int((entry / "size").read_text().strip())
        except (OSError, ValueError):
            sectors = 0
        model = ""
        for candidate in (entry / "device" / "model", entry / "device" / "name"):
            try:
                model = candidate.read_text().strip()
                if model:
                    break
            except OSError:
                pass
        item = {
            "name": name,
            "model": model or name,
            "capacity_bytes": sectors * 512,
            "smart_available": False,
            "health": "unknown",
            "temperature_celsius": None,
        }
        device = devices / name
        if not device.exists():
            item["smart_diagnostic"] = "Périphérique absent dans /dev"
            disks.append(item)
            continue
        try:
            result = subprocess.run(
                ["smartctl", "--json", "--all", str(device)],
                capture_output=True, text=True, timeout=15, check=False
            )
            # smartctl uses non-zero exit codes for health flags as well as errors;
            # its JSON report is still useful and must be parsed regardless.
            output = result.stdout or ""
            json_start = output.find("{")
            data = json.loads(output[json_start:]) if json_start >= 0 else {}
            smart = data.get("smart_status", {})
            support = data.get("smart_support", {})
            ata_attributes = data.get("ata_smart_attributes", {}).get("table", [])
            nvme_health = data.get("nvme_smart_health_information_log", {})
            item["smartctl_exit_code"] = result.returncode
            item["smart_available"] = (
                support.get("available") is True
                or "passed" in smart
                or bool(ata_attributes)
                or bool(nvme_health)
            )
            if "passed" in smart:
                item["health"] = "good" if smart.get("passed") else "warning"
            messages = []
            for message in data.get("smartctl", {}).get("messages", []):
                if isinstance(message, dict) and message.get("string"):
                    messages.append(str(message["string"]))
            if result.stderr.strip():
                messages.append(result.stderr.strip())
            if not item["smart_available"]:
                diagnostic = " · ".join(messages)
                if "permission denied" in diagnostic.lower():
                    diagnostic = "Accès au disque refusé (permissions du conteneur)"
                elif "smart support is: disabled" in diagnostic.lower():
                    diagnostic = "SMART désactivé sur le disque"
                elif not diagnostic:
                    diagnostic = "smartctl n'a pas détecté SMART sur ce disque"
                item["smart_diagnostic"] = diagnostic[:180]
            elif item["health"] == "unknown":
                item["smart_diagnostic"] = "SMART détecté, état de santé non communiqué"
            temp = data.get("temperature", {}).get("current")
            if temp is None:
                temp = nvme_health.get("temperature")
            if temp is None:
                for attr in ata_attributes:
                    if str(attr.get("name", "")).lower() in ("temperature_celsius", "temperature"):
                        raw = attr.get("raw", {}).get("value")
                        if isinstance(raw, (int, float)):
                            temp = raw
                            break
            if isinstance(temp, (int, float)) and -10 <= temp <= 150:
                item["temperature_celsius"] = round(float(temp), 1)
        except FileNotFoundError:
            item["smart_diagnostic"] = "smartmontools absent du conteneur"
        except PermissionError:
            item["smart_diagnostic"] = "Accès au disque refusé (permissions du conteneur)"
        except subprocess.TimeoutExpired:
            item["smart_diagnostic"] = "Délai de réponse SMART dépassé"
        except (OSError, ValueError, TypeError) as error:
            item["smart_diagnostic"] = ("Erreur smartctl : " + str(error))[:180]
        disks.append(item)
    return {"available": True, "items": disks}

DOCKER_API_URL = os.environ.get("DOCKER_API_PROXY_URL", "").strip().rstrip("/")
DOCKER_METRICS_INTERVAL = max(30, int(os.environ.get("DOCKER_METRICS_INTERVAL_SECONDS", "60")))
CONTAINER_METRICS_CACHE = None
CONTAINER_METRICS_LAST_CHECK = 0.0

def collect_container_metrics():
    """Read a small, allow-listed Docker status summary through a private read-only API proxy."""
    global CONTAINER_METRICS_CACHE, CONTAINER_METRICS_LAST_CHECK
    now = time.monotonic()
    if CONTAINER_METRICS_CACHE is not None and now - CONTAINER_METRICS_LAST_CHECK < DOCKER_METRICS_INTERVAL:
        return CONTAINER_METRICS_CACHE
    if not DOCKER_API_URL:
        CONTAINER_METRICS_CACHE = {"available": False, "reason": "docker_api_proxy_not_configured", "items": []}
        CONTAINER_METRICS_LAST_CHECK = now
        return CONTAINER_METRICS_CACHE

    def get_json(path, timeout=8):
        request = urllib.request.Request(DOCKER_API_URL + path, headers={"Accept": "application/json"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise RuntimeError("Docker API HTTP " + str(response.status))
            return json.loads(response.read().decode("utf-8"))

    try:
        summaries = get_json("/containers/json?all=1")
        if not isinstance(summaries, list):
            raise RuntimeError("Réponse Docker inattendue")
        from concurrent.futures import ThreadPoolExecutor

        def inspect_one(summary):
            container_id = str(summary.get("Id", ""))
            names = summary.get("Names") or []
            name = str(names[0] if names else container_id[:12]).lstrip("/")
            state = str(summary.get("State") or "unknown").lower()
            image = str(summary.get("Image") or "Image inconnue")[:120]
            health = "none"
            restart_count = None
            started_at = None
            inspect_error = None
            if container_id:
                try:
                    details = get_json("/containers/" + container_id + "/json", timeout=5)
                    state_data = details.get("State") or {}
                    state = str(state_data.get("Status") or state).lower()
                    health_data = state_data.get("Health") or {}
                    health = str(health_data.get("Status") or "none").lower()
                    restart_count = details.get("RestartCount")
                    started_at = state_data.get("StartedAt")
                except Exception:
                    inspect_error = "Détails indisponibles"
            return {
                "id": container_id[:12],
                "name": name[:100],
                "image": image,
                "state": state,
                "health": health,
                "restart_count": restart_count if isinstance(restart_count, int) else None,
                "started_at": started_at,
                "inspect_error": inspect_error,
            }

        with ThreadPoolExecutor(max_workers=5) as pool:
            items = list(pool.map(inspect_one, summaries[:60]))
        CONTAINER_METRICS_CACHE = {
            "available": True,
            "measured_at": datetime.now(timezone.utc).isoformat(),
            "total": len(summaries),
            "items": items,
        }
    except Exception as error:
        CONTAINER_METRICS_CACHE = {
            "available": False,
            "reason": "docker_api_unavailable",
            "detail": str(error)[:160],
            "items": [],
        }
    CONTAINER_METRICS_LAST_CHECK = time.monotonic()
    return CONTAINER_METRICS_CACHE

def collect_rtc_metrics():
    """Inspect host RTC/wakealarm capabilities without changing any power setting."""
    sysfs = Path("/host/sys")
    proc = Path("/host/proc")
    rtc_root = sysfs / "class" / "rtc"
    items = []
    if rtc_root.is_dir():
        for rtc in sorted(rtc_root.glob("rtc*")):
            def read_text(path):
                try:
                    return path.read_text().strip()
                except (OSError, UnicodeError):
                    return None
            name = read_text(rtc / "name") or rtc.name
            wakealarm = read_text(rtc / "wakealarm")
            wakeup = read_text(rtc / "device" / "power" / "wakeup")
            items.append({
                "device": rtc.name,
                "name": name,
                "wakealarm_available": (rtc / "wakealarm").exists(),
                "wakealarm_value": wakealarm,
                "device_wakeup": wakeup,
                "date": read_text(rtc / "date"),
                "time": read_text(rtc / "time"),
            })
    driver_rtc = proc / "driver" / "rtc"
    driver_info = None
    try:
        driver_info = driver_rtc.read_text()[:4000]
    except OSError:
        pass
    return {
        "available": bool(items),
        "rtc_count": len(items),
        "devices": items,
        "driver_info": driver_info,
        "power_state_options": (sysfs / "power" / "state").read_text().strip()
            if (sysfs / "power" / "state").is_file() else None,
        "power_disk_options": (sysfs / "power" / "disk").read_text().strip()
            if (sysfs / "power" / "disk").is_file() else None,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }

def safe_collect_rtc_metrics():
    try:
        return collect_rtc_metrics()
    except Exception as error:
        return {"available": False, "reason": "rtc_metrics_error", "detail": str(error)[:200], "devices": []}

def collect_backup_metrics():
    """Measure the backup filesystem and optional read-only host telemetry."""
    usage = shutil.disk_usage(BACKUP_DIR)
    files = list(BACKUP_DIR.glob("*.json"))
    backup_bytes = 0
    for path in files:
        try:
            if path.is_file():
                backup_bytes += path.stat().st_size
        except FileNotFoundError:
            pass
    latest = BACKUP_DIR / "latest.json"
    latest_at = datetime.fromtimestamp(latest.stat().st_mtime, timezone.utc).isoformat() if latest.exists() else datetime.now(timezone.utc).isoformat()
    return {
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "latest_backup_at": latest_at,
        "filesystem_total_bytes": usage.total,
        "filesystem_used_bytes": usage.used,
        "filesystem_free_bytes": usage.free,
        "backup_bytes": backup_bytes,
        "archive_count": sum(1 for path in BACKUP_DIR.glob("applications_*.json") if path.is_file()),
        "host_metrics": safe_collect_host_metrics(),
        "disk_metrics": safe_collect_disk_metrics(),
        "container_metrics": collect_container_metrics(),
        "rtc_metrics": safe_collect_rtc_metrics(),
        "update_status": dict(UPDATE_STATUS),
    }

def safe_collect_host_metrics():
    """Never let an unavailable host sensor interrupt a successful backup."""
    try:
        return collect_host_metrics()
    except Exception as error:
        return {"available": False, "reason": "host_metrics_error", "detail": str(error)[:240]}

def safe_collect_disk_metrics():
    try:
        return collect_disk_metrics()
    except Exception as error:
        return {"available": False, "reason": "disk_metrics_error", "detail": str(error)[:200], "items": []}

def report_backup_success(content: bytes):
    if not STATUS_ENDPOINT:
        log("AVERTISSEMENT : NAS_STATUS_URL absent, transfert non signalé au tableau de bord.")
        return
    metrics = collect_backup_metrics()
    host = metrics.get("host_metrics", {})
    if host.get("available"):
        log("Mesures hôte collectées : CPU/RAM/charge/uptime ; capteurs température : " + ("accessibles." if host.get("sysfs_available") else "non accessibles."))
    else:
        log("Mesures hôte indisponibles : " + str(host.get("reason", "cause inconnue")))
    payload = json.dumps({
        "action": "backup_success",
        "file": "latest.json",
        "sha256": hashlib.sha256(content).hexdigest(),
        "metrics": metrics,
    }).encode("utf-8")
    request = urllib.request.Request(
        STATUS_ENDPOINT,
        data=payload,
        headers={
            "x-nas-backup-token": TOKEN,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
            if response.status != 200 or result.get("backup_recorded") is not True:
                raise RuntimeError("Confirmation de transfert non reçue")
        log("Transfert NAS confirmé dans le tableau de bord.")
    except Exception as error:
        log(f"AVERTISSEMENT : fichier enregistré sur le NAS, mais confirmation Supabase impossible : {error}")
        raise RuntimeError(f"Confirmation de sauvegarde Supabase impossible : {str(error)[:180]}") from error

def report_backup_failure(error):
    """Report a failed backup cycle so the dashboard can alert the user."""
    if not STATUS_ENDPOINT:
        log("ÉCHEC : NAS_STATUS_URL absent ; impossible de signaler l'échec au tableau de bord.")
        return
    message = " ".join(str(error).replace("\\r", " ").replace("\\n", " ").split())[:300] or "Erreur inconnue"
    payload = json.dumps({"action": "backup_failure", "message": message}).encode("utf-8")
    request = urllib.request.Request(
        STATUS_ENDPOINT,
        data=payload,
        headers={
            "x-nas-backup-token": TOKEN,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))
            if response.status != 200 or result.get("backup_failed") is not True:
                raise RuntimeError("Confirmation de signalement non reçue")
        log("Échec de sauvegarde transmis au tableau de bord.")
    except Exception as report_error:
        log(f"Impossible de signaler l'échec à Supabase : {report_error}")

def send_live_metrics():
    """Publish fresh host and storage measurements without recording a backup."""
    if not STATUS_ENDPOINT:
        return
    try:
        metrics = collect_backup_metrics()
        payload = json.dumps({"action": "telemetry", "metrics": metrics}).encode("utf-8")
        request = urllib.request.Request(
            STATUS_ENDPOINT,
            data=payload,
            headers={
                "x-nas-backup-token": TOKEN,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=15) as response:
            if response.status != 200:
                raise RuntimeError(f"HTTP {response.status}")
    except Exception as error:
        log(f"Envoi des mesures en direct impossible : {error}")

def telemetry_loop():
    while True:
        send_live_metrics()
        time.sleep(METRICS_INTERVAL)

UPDATE_SOURCE_URL = os.environ.get(
    "UPDATE_SOURCE_URL",
    "https://raw.githubusercontent.com/courtayd-blip/mes-applications/main/nas-backup/backup.py",
).strip()
UPDATE_CHECK_INTERVAL = max(300, int(os.environ.get("UPDATE_CHECK_INTERVAL_SECONDS", "21600")))

def check_for_updates():
    """Fetch the trusted GitHub collector source and safely restart on a valid change."""
    global UPDATE_STATUS
    checked_at = datetime.now(timezone.utc).isoformat()
    if not UPDATE_SOURCE_URL:
        UPDATE_STATUS = {"state": "error", "last_check_at": checked_at, "message": "Adresse de mise à jour absente"}
        return
    try:
        request = urllib.request.Request(
            UPDATE_SOURCE_URL,
            headers={"User-Agent": "NAS-App-Backup-Updater", "Cache-Control": "no-cache"},
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            if response.status != 200:
                raise RuntimeError(f"HTTP {response.status}")
            source = response.read()
        if len(source) < 1000 or len(source) > 2_000_000:
            raise RuntimeError("Taille du fichier distant inattendue")
        current = CURRENT_SOURCE_PATH.read_bytes()
        remote_digest = hashlib.sha256(source).hexdigest()
        if REJECTED_PATH.is_file() and REJECTED_PATH.read_text(encoding="utf-8").strip() == remote_digest:
            UPDATE_STATUS = {"state": "rejected", "last_check_at": checked_at, "message": "Version écartée après échec des tests ; attente d'une nouvelle version"}
            log("Mise à jour ignorée : cette version a déjà échoué lors de sa validation.")
            return
        if remote_digest == hashlib.sha256(current).hexdigest():
            UPDATE_STATUS = {"state": "current", "last_check_at": checked_at, "message": "Version actuelle confirmée"}
            log("Mise à jour : application déjà à jour.")
            return
        compile(source.decode("utf-8"), str(CANDIDATE_PATH), "exec")
        UPDATE_STATE_DIR.mkdir(parents=True, exist_ok=True)
        atomic_write(CANDIDATE_PATH, source)
        UPDATE_STATUS = {"state": "updated", "last_check_at": checked_at, "message": "Nouvelle version vérifiée ; activation après premier cycle réussi"}
        log("Nouvelle version téléchargée et compilée. Elle sera conservée seulement après un premier cycle de sauvegarde réussi.")
        os.execv(sys.executable, [sys.executable, str(CANDIDATE_PATH)])
    except Exception as error:
        UPDATE_STATUS = {"state": "error", "last_check_at": checked_at, "message": ("Contrôle impossible : " + str(error))[:220]}
        log(f"Vérification des mises à jour impossible ; fonctionnement actuel conservé : {error}")

def rollback_candidate(reason):
    """Return to the stable collector after repeated failed trial backup cycles."""
    global CANDIDATE_FAILURES
    if CURRENT_SOURCE_PATH.resolve() != CANDIDATE_PATH.resolve():
        return False
    CANDIDATE_FAILURES += 1
    log(f"Échec du cycle de validation {CANDIDATE_FAILURES}/{MAX_CANDIDATE_FAILURES} : {reason}")
    if CANDIDATE_FAILURES < MAX_CANDIDATE_FAILURES:
        return False
    stable = UPDATE_STATE_DIR / "active.py"
    if not stable.is_file():
        stable = Path("/app/backup.py")
    if not stable.is_file():
        log("Retour arrière impossible : version stable introuvable.")
        return False
    try:
        REJECTED_PATH.parent.mkdir(parents=True, exist_ok=True)
        REJECTED_PATH.write_text(hashlib.sha256(CANDIDATE_PATH.read_bytes()).hexdigest(), encoding="utf-8")
    except Exception as error:
        log(f"Impossible d'enregistrer la version écartée : {error}")
    log("La nouvelle version a échoué trois cycles : retour automatique à la version stable.")
    os.execv(sys.executable, [sys.executable, str(stable)])
    return True

def promote_candidate_if_healthy():
    """Promote a downloaded update only after it has completed a valid backup cycle.

    Until promotion, Docker restarts continue to use the previous stable script.
    """
    global CURRENT_SOURCE_PATH
    if CURRENT_SOURCE_PATH.resolve() != CANDIDATE_PATH.resolve() or not CANDIDATE_PATH.is_file():
        return
    UPDATE_STATE_DIR.mkdir(parents=True, exist_ok=True)
    active = UPDATE_STATE_DIR / "active.py"
    previous = UPDATE_STATE_DIR / "previous.py"
    if active.is_file():
        atomic_write(previous, active.read_bytes())
    else:
        original = Path("/app/backup.py")
        if original.is_file():
            atomic_write(previous, original.read_bytes())
    os.replace(CANDIDATE_PATH, active)
    CURRENT_SOURCE_PATH = active
    log("Mise à jour validée : première sauvegarde réussie ; nouvelle version persistée sur le NAS.")

def main():
    if not ENDPOINT or not TOKEN:
        log("ERREUR : SUPABASE_FUNCTION_URL ou NAS_BACKUP_TOKEN absent.")
        sys.exit(1)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    log("Service NAS démarré. Vérification des mises à jour au démarrage puis toutes les "
        f"{UPDATE_CHECK_INTERVAL // 3600} heures ; sauvegardes toutes les "
        f"{INTERVAL} secondes ; mesures CPU/RAM/stockage toutes les {METRICS_INTERVAL} secondes.")
    # Check before publishing telemetry so the dashboard never receives an initial
    # "waiting" state when the update check can already be completed.
    check_for_updates()
    last_update_check = time.monotonic()
    threading.Thread(target=telemetry_loop, daemon=True).start()
    while True:
        now = time.monotonic()
        if now - last_update_check >= UPDATE_CHECK_INTERVAL:
            check_for_updates()
            last_update_check = time.monotonic()
        try:
            content = fetch_backup()
            save_snapshot(content)
            report_backup_success(content)
            promote_candidate_if_healthy()
        except urllib.error.HTTPError as error:
            log(f"ERREUR HTTP {error.code} pendant la sauvegarde.")
            report_backup_failure(f"HTTP {error.code}")
            rollback_candidate(f"HTTP {error.code}")
        except Exception as error:
            log(f"ERREUR de sauvegarde : {error}")
            report_backup_failure(error)
            rollback_candidate(str(error)[:180])
        time.sleep(INTERVAL)

if __name__ == "__main__":
    main()
