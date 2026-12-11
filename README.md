# whisper-claude

Audiodateien mit **Whisper auf dem eigenen Server** transkribieren – direkt aus **Claude Desktop**.

Du sagst Claude „Transkribiere ~/Aufnahmen/meeting.m4a“. Die Datei wird auf deinen Server
hochgeladen, dort mit [faster-whisper](https://github.com/SYSTRAN/faster-whisper) transkribiert,
und Claude bekommt den Text zurück – zum Zusammenfassen, Übersetzen oder Weiterverarbeiten.
Keine Cloud, keine Kosten pro Minute.

```
Claude Desktop ──► MCP-Connector (dein PC) ──HTTP──► Whisper-Server (Proxmox-LXC) ──► Transkript
```

- **server/** – schlanker Whisper-Server mit OpenAI-kompatibler API, läuft direkt in einem
  Debian-LXC (ohne Docker), optimiert für reinen CPU-Betrieb
- **client/** – MCP-Connector für Claude Desktop

## Server im Proxmox-LXC einrichten

**LXC anlegen:** Debian 12 oder 13, unprivilegiert, feste IP. Empfehlung für CPU-Betrieb:

| Modell | Kerne | RAM |
|---|---|---|
| `medium` | 4+ | 4 GB |
| `large-v3-turbo` (Standard) | 8+ | 6–8 GB |
| `large-v3` | 8+ | 8+ GB |

Dazu ca. 20 GB Speicher.

**Installieren** (als root im Container):

```bash
apt update && apt install -y git
git clone https://github.com/Krypt0pr0xy/whisper-mcp.git /opt/whisper-claude
bash /opt/whisper-claude/server/install.sh
```

Am Ende zeigt das Skript deinen API-Schlüssel an. Beim ersten Start wird das Modell
heruntergeladen (gut 1,5 GB bei `large-v3-turbo`).

```bash
curl http://localhost:9000/health      # Test
journalctl -u whisper -f               # Logs
```

**Einstellungen** stehen in `/etc/whisper.env` (Modell, Sprache, Threads, API-Schlüssel,
maximale Upload-Größe).
Nach Änderungen: `systemctl restart whisper`.

**Update:**

```bash
bash /opt/whisper-claude/server/update.sh
```

Holt den neuesten Code, aktualisiert faster-whisper und startet den Dienst neu.
Deine `/etc/whisper.env` bleibt unverändert; neue Einstellungen werden nur gemeldet.

### API

OpenAI-kompatibel, funktioniert also auch mit anderen Tools, die die Whisper-API von OpenAI
sprechen:

```bash
curl http://<LXC-IP>:9000/v1/audio/transcriptions \
  -H "Authorization: Bearer <SCHLUESSEL>" \
  -F file=@aufnahme.m4a -F model=whisper-1 -F response_format=text
```

`response_format`: `json` (Standard), `text`, `srt`, `vtt`, `verbose_json`.
Stille wird automatisch übersprungen, Aufträge laufen nacheinander.

## Claude Desktop verbinden

Auf dem Rechner, auf dem Claude Desktop läuft:

```bash
git clone https://github.com/Krypt0pr0xy/whisper-mcp.git whisper-claude
cd whisper-claude/client
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip
```

Dann in Claude Desktop unter *Einstellungen → Entwickler → Konfiguration bearbeiten* den
Eintrag aus [`client/claude_desktop_config.example.json`](client/claude_desktop_config.example.json)
übernehmen, Pfade, Server-IP und Schlüssel anpassen und Claude Desktop neu starten.
(Windows: `.venv\\Scripts\\python.exe` als `command`.)

Claude hat danach zwei Tools:

- `transcribe` – Audio-/Videodatei per Pfad transkribieren (optional Sprache und Format, z. B. `srt`)
- `whisper_status` – prüft, ob der Server erreichbar ist

Update des Connectors: `git pull` im Repo-Ordner, dann Claude Desktop neu starten.

## Von überall: Claude Remote auf dem Server

Läuft auf demselben Server auch Claude Code mit Remote Control (z. B. über
[claude-rc](https://github.com/Krypt0pr0xy/claude-rc)), braucht es weder Connector noch Tunnel:
Sitzungen aus claude.ai/code oder der Claude-App laufen dann direkt auf dem Server, und eine im
Chat geschickte Datei liegt dort lokal.

`install.sh` richtet dafür zusätzlich ein:

- den Befehl `transkribieren DATEI [-l SPRACHE] [-f FORMAT] [-o AUSGABE]`
- den Skill `transkribieren` unter `/root/.claude/skills/`, damit Claude den Befehl von selbst nutzt

Dann reicht es, in einer Sitzung eine Aufnahme zu schicken und z. B. „Fasse mir diese Aufnahme
zusammen“ zu schreiben – vom PC oder vom Handy, auch unterwegs.

## Sicherheit

Der Server lauscht auf Port 9000 und ist per API-Schlüssel geschützt, die Verbindung ist aber
unverschlüsselt. Im Heimnetz ist das in Ordnung. Für Zugriff von unterwegs den Port **nicht**
ins Internet freigeben, sondern einen Reverse Proxy mit HTTPS (Caddy, Nginx Proxy Manager) oder
Tailscale/WireGuard davorschalten.

## Lizenz

MIT
