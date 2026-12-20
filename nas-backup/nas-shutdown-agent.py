#!/usr/bin/env python3
"""Root-only OMV agent: poll Supabase for an authenticated NAS shutdown request."""
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime

ENDPOINT = os.environ.get("NAS_SHUTDOWN_URL", "").strip()
TOKEN = os.environ.get("NAS_BACKUP_TOKEN", "").strip()
INTERVAL = max(15, int(os.environ.get("NAS_SHUTDOWN_POLL_SECONDS", "30")))

def log(message):
    print(f"[{datetime.now().astimezone().isoformat(timespec='seconds')}] {message}", flush=True)

def check():
    request = urllib.request.Request(
        ENDPOINT,
        headers={"x-nas-backup-token": TOKEN, "Accept": "application/json"},
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if payload.get("shutdown") is True and payload.get("request_id"):
        log(f"Demande d'arrêt validée (référence {payload['request_id']}). Arrêt du NAS.")
        command = shutil.which("poweroff") or "/usr/sbin/poweroff"
        subprocess.run([command], check=True)
        return True
    return False

def main():
    if not ENDPOINT or not TOKEN:
        raise SystemExit("NAS_SHUTDOWN_URL ou NAS_BACKUP_TOKEN absent.")
    log(f"Agent d'arrêt OMV démarré. Vérification toutes les {INTERVAL} secondes.")
    while True:
        try:
            if check():
                return
        except urllib.error.HTTPError as error:
            log(f"Erreur HTTP {error.code} pendant la vérification.")
        except Exception as error:
            log(f"Vérification impossible : {error}")
        time.sleep(INTERVAL)

if __name__ == "__main__":
    main()
