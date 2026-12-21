#!/usr/bin/env bash
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Relance ce script avec sudo."
  exit 1
fi

AGENT_URL="https://raw.githubusercontent.com/courtayd-blip/mes-applications/main/nas-backup/nas-shutdown-agent.py"
DEST="/usr/local/sbin/nas-shutdown-agent.py"
ENV_FILE="/etc/default/nas-shutdown-agent"
SERVICE="/etc/systemd/system/nas-shutdown-agent.service"
FUNCTION_URL="https://wimxwebgokzqmnsdukkm.supabase.co/functions/v1/nas-shutdown"

echo "Installation de l'agent de programmation RTC et d'arrêt sécurisé du NAS."
NAS_TOKEN=""
if [[ -r "$ENV_FILE" ]]; then
  NAS_TOKEN="$(sed -n 's/^NAS_BACKUP_TOKEN=//p' "$ENV_FILE" | head -n 1)"
fi
if [[ -n "$NAS_TOKEN" ]]; then
  echo "Token existant réutilisé sans l'afficher."
else
  echo "Récupère dans Portainer la valeur de NAS_BACKUP_TOKEN du conteneur nas-app-backups."
  echo "Ne la colle pas dans une conversation. Elle sera saisie localement ici."
  if [[ ! -r /dev/tty ]]; then
    echo "Terminal interactif requis."
    exit 1
  fi
  read -r -s -p "Colle le token NAS_BACKUP_TOKEN puis appuie sur Entrée : " NAS_TOKEN </dev/tty
  echo
  if [[ -z "$NAS_TOKEN" ]]; then
    echo "Token vide : installation annulée."
    exit 1
  fi
fi

command -v python3 >/dev/null || { echo "Python 3 est requis."; exit 1; }
tmp="$(mktemp)"
trap 'rm -f "$tmp"; unset NAS_TOKEN' EXIT
curl -fsSL "$AGENT_URL" -o "$tmp"
install -o root -g root -m 0755 "$tmp" "$DEST"

umask 077
printf 'NAS_SHUTDOWN_URL=%s\nNAS_BACKUP_TOKEN=%s\nNAS_SHUTDOWN_POLL_SECONDS=30\n' "$FUNCTION_URL" "$NAS_TOKEN" > "$ENV_FILE"
chown root:root "$ENV_FILE"
chmod 600 "$ENV_FILE"
unset NAS_TOKEN

cat > "$SERVICE" <<'UNIT'
[Unit]
Description=Secure remote shutdown request listener for OMV
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=root
EnvironmentFile=/etc/default/nas-shutdown-agent
Environment=TZ=Europe/Paris
ExecStart=/usr/bin/python3 /usr/local/sbin/nas-shutdown-agent.py
Restart=always
RestartSec=10
NoNewPrivileges=false

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable --now nas-shutdown-agent.service
sleep 2
systemctl --no-pager --full status nas-shutdown-agent.service || true
echo
echo "Installation terminée. L'agent vérifie les demandes toutes les 30 secondes."
