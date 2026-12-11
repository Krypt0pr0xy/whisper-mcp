#!/usr/bin/env bash
# Erstinstallation des Whisper-Servers im Debian-LXC (Debian 12/13), ohne Docker.
#
#   apt install -y git
#   git clone https://github.com/Krypt0pr0xy/whisper-mcp.git /opt/whisper-claude
#   bash /opt/whisper-claude/server/install.sh
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
DATA_DIR=/var/lib/whisper
ENV_FILE=/etc/whisper.env

if [[ "$REPO_DIR" != "/opt/whisper-claude" ]]; then
  echo "Bitte das Repo nach /opt/whisper-claude klonen (aktuell: $REPO_DIR)." >&2
  exit 1
fi
[[ $EUID -eq 0 ]] || { echo "Bitte als root ausführen." >&2; exit 1; }

apt-get update
apt-get install -y python3 python3-venv python3-pip openssl git

id whisper &>/dev/null || useradd --system --home "$DATA_DIR" --shell /usr/sbin/nologin whisper
mkdir -p "$DATA_DIR/models" "$DATA_DIR/hf"
chown -R whisper:whisper "$DATA_DIR"

python3 -m venv "$REPO_DIR/venv"
"$REPO_DIR/venv/bin/pip" install --upgrade pip
"$REPO_DIR/venv/bin/pip" install --upgrade -r "$REPO_DIR/server/requirements.txt"

if [[ ! -f "$ENV_FILE" ]]; then
  sed -e "s/^WHISPER_THREADS=.*/WHISPER_THREADS=$(nproc)/" \
      -e "s/^WHISPER_API_KEY=.*/WHISPER_API_KEY=$(openssl rand -hex 32)/" \
      "$REPO_DIR/server/whisper.env.example" > "$ENV_FILE"
  chmod 0640 "$ENV_FILE"
  chown root:whisper "$ENV_FILE"
  echo "Konfiguration angelegt: $ENV_FILE"
else
  echo "Vorhandene Konfiguration bleibt unverändert: $ENV_FILE"
fi

install -m 0644 "$REPO_DIR/server/whisper.service" /etc/systemd/system/whisper.service
systemctl daemon-reload
systemctl enable --now whisper

# Befehl "transkribieren" und Claude-Code-Skill (für Claude Remote / claude-rc auf diesem Server)
ln -sfn "$REPO_DIR/claude-code/transkribieren" /usr/local/bin/transkribieren
if [[ -d /root/.claude ]]; then
  mkdir -p /root/.claude/skills
  ln -sfn "$REPO_DIR/claude-code/skill" /root/.claude/skills/transkribieren
fi

cat <<EOF

Fertig. Beim ersten Start wird das Modell heruntergeladen (kann ein paar Minuten dauern).
  Status:   systemctl status whisper
  Logs:     journalctl -u whisper -f
  Test:     curl http://localhost:9000/health
  Update:   bash /opt/whisper-claude/server/update.sh

Dein API-Schlüssel (für die Claude-Desktop-Konfiguration):
  $(grep '^WHISPER_API_KEY=' "$ENV_FILE" | cut -d= -f2)
EOF
