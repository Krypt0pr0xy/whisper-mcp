---
name: transkribieren
description: Audio- oder Videodateien mit dem eigenen Whisper-Server auf diesem Rechner in Text umwandeln. Verwenden, wenn der Nutzer eine Audio-/Videodatei schickt oder nennt (mp3, m4a, wav, ogg, opus, flac, mp4, mov, webm ...) und sie transkribiert, zusammengefasst, übersetzt, durchsucht oder anders ausgewertet haben möchte – z. B. "fasse mir diese Aufnahme zusammen", "was wird in der Sprachnachricht gesagt", "mach Untertitel".
---

# Audio transkribieren (lokaler Whisper-Server)

Auf diesem Rechner läuft ein Whisper-Server (faster-whisper, Dienst `whisper`, Port 9000).
Der Befehl `transkribieren` schickt eine Datei dorthin, speichert das Transkript und gibt es aus.

## Wo liegt die Datei?

Dateien, die der Nutzer im Chat schickt, liegen unter `/root/.claude/uploads/<sitzung>/`.
Wenn kein Pfad genannt ist, dort nach der neuesten Audio-/Videodatei suchen:

```bash
ls -t /root/.claude/uploads/*/* 2>/dev/null | grep -iE '\.(mp3|m4a|wav|ogg|oga|opus|flac|aac|wma|amr|webm|mp4|m4v|mov|mkv|avi|mpe?g|3gp)$' | head
```

## Transkribieren

```bash
transkribieren "/pfad/zur/aufnahme.m4a" -o "<scratchpad>/aufnahme.txt"
```

- `-l de|en|auto` – Sprache; ohne Angabe gilt die Servereinstellung (Deutsch).
  Bei offensichtlich fremdsprachigen Aufnahmen `-l auto` nehmen.
- `-f srt` bzw. `-f vtt` für Untertitel, `-f verbose_json` für Zeitstempel je Abschnitt
  (z. B. wenn der Nutzer wissen will, *wann* etwas gesagt wurde).
- `-o` – Ausgabedatei. Ins Scratchpad der Sitzung schreiben, nicht in den Upload-Ordner.

Die Transkription läuft auf der CPU und dauert grob ein Viertel bis die Hälfte der Audiodauer.
Der Befehl meldet die Dauer zuerst. Bei Aufnahmen über ca. 15 Minuten den Befehl im
Hintergrund starten (`run_in_background`) und auf die Fertigmeldung warten, statt in den
Timeout zu laufen. Dem Nutzer kurz sagen, wie lange es ungefähr dauert.

## Danach

- Lange Transkripte aus der Ausgabedatei in Teilen lesen, statt alles auf einmal auszugeben.
- Dann tun, worum der Nutzer gebeten hat (Zusammenfassung, Stichpunkte, Aufgaben, Übersetzung ...).
  Das komplette Transkript nur zeigen, wenn danach gefragt wird.
- Whisper verhört sich bei Namen und Fachbegriffen manchmal (z. B. „BoxMox“ statt „Proxmox“).
  Offensichtliche Fehler stillschweigend korrigieren, unsichere Stellen kennzeichnen.

## Wenn es nicht geht

```bash
curl -s http://127.0.0.1:9000/health      # läuft der Server?
systemctl status whisper --no-pager
journalctl -u whisper -n 50 --no-pager
```

Beim ersten Start nach einem Neustart lädt der Server das Modell, das dauert ein paar Sekunden.
