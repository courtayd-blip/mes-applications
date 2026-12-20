#!/usr/bin/env python3
"""Pull Supabase app backups to the NAS. No third-party Python packages required."""
import hashlib
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ENDPOINT = os.environ.get("SUPABASE_FUNCTION_URL", "").strip()
STATUS_ENDPOINT = os.environ.get("NAS_STATUS_URL", "").strip()
TOKEN = os.environ.get("NAS_BACKUP_TOKEN", "").strip()
INTERVAL = max(60, int(os.environ.get("BACKUP_INTERVAL_SECONDS", "300")))
RETENTION_DAYS = max(7, int(os.environ.get("BACKUP_RETENTION_DAYS", "90")))
BACKUP_DIR = Path("/backups")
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
        raise RuntimeError("Une ou plusieurs sauvegardes d'applications manquent : aucun fichier écrit")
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

def collect_backup_metrics():
    """Measure only the filesystem mounted at /backups and its backup files."""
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
    }

def report_backup_success(content: bytes):
    if not STATUS_ENDPOINT:
        log("AVERTISSEMENT : NAS_STATUS_URL absent, transfert non signalé au tableau de bord.")
        return
    payload = json.dumps({
        "action": "backup_success",
        "file": "latest.json",
        "sha256": hashlib.sha256(content).hexdigest(),
        "metrics": collect_backup_metrics(),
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

def main():
    if not ENDPOINT or not TOKEN:
        log("ERREUR : SUPABASE_FUNCTION_URL ou NAS_BACKUP_TOKEN absent.")
        sys.exit(1)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    log("Service de sauvegarde NAS démarré. Vérification toutes les "
        f"{INTERVAL} secondes.")
    while True:
        try:
            content = fetch_backup()
            save_snapshot(content)
            report_backup_success(content)
        except urllib.error.HTTPError as error:
            log(f"ERREUR HTTP {error.code} pendant la sauvegarde.")
        except Exception as error:
            log(f"ERREUR de sauvegarde : {error}")
        time.sleep(INTERVAL)

if __name__ == "__main__":
    main()
