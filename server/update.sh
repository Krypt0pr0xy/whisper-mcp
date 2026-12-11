#!/usr/bin/env bash
# Aktualisiert Code und Python-Pakete. /etc/whisper.env bleibt unverändert.
#   bash /opt/whisper-claude/server/update.sh
set -euo pipefail

REPO_DIR=/opt/whisper-claude
[[ $EUID -eq 0 ]] || { echo "Bitte als root ausführen." >&2; exit 1; }
cd "$REPO_DIR"

before="$(git rev-parse HEAD)"
git pull --ff-only
after="$(git rev-parse HEAD)"

"$REPO_DIR/venv/bin/pip" install --upgrade -r "$REPO_DIR/server/requirements.txt"

if ! cmp -s "$REPO_DIR/server/whisper.service" /etc/systemd/system/whisper.service; then
  install -m 0644 "$REPO_DIR/server/whisper.service" /etc/systemd/system/whisper.service
  systemctl daemon-reload
  echo "systemd-Dienst aktualisiert."
fi

# Neue Einstellungen aus der Vorlage melden, ohne die eigene Konfiguration anzufassen
missing="$(comm -23 \
  <(grep -oE '^[A-Z_]+=' server/whisper.env.example | sort -u) \
  <(grep -oE '^[A-Z_]+=' /etc/whisper.env | sort -u) || true)"
if [[ -n "$missing" ]]; then
  echo "Hinweis: neue Einstellungen in whisper.env.example, die in /etc/whisper.env fehlen:"
  echo "$missing" | sed 's/=$//; s/^/  /'
fi

# Befehl "transkribieren" und Claude-Code-Skill (für Claude Remote / claude-rc auf diesem Server)
ln -sfn "$REPO_DIR/claude-code/transkribieren" /usr/local/bin/transkribieren
if [[ -d /root/.claude ]]; then
  mkdir -p /root/.claude/skills
  ln -sfn "$REPO_DIR/claude-code/skill" /root/.claude/skills/transkribieren
fi

systemctl restart whisper

if [[ "$before" == "$after" ]]; then
  echo "Code war aktuell, Pakete wurden geprüft und der Dienst neu gestartet."
else
  echo "Aktualisiert: ${before:0:7} -> ${after:0:7}"
  git --no-pager log --oneline "$before..$after"
fi
