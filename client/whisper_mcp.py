"""
MCP-Server für Claude Desktop: lädt eine lokale Audio-/Videodatei auf deinen
Whisper-Server hoch und gibt Claude das Transkript zurück.

Benötigt:  pip install "mcp[cli]" httpx
Konfiguration über Umgebungsvariablen (siehe claude_desktop_config.json):
  WHISPER_URL      z. B. https://whisper.meinserver.de  oder  http://127.0.0.1:9000
  WHISPER_API_KEY  derselbe Schlüssel wie in whisper.env auf dem Server
"""

import os
from pathlib import Path

import httpx
from mcp.server.fastmcp import FastMCP

WHISPER_URL = os.environ.get("WHISPER_URL", "http://127.0.0.1:9000").rstrip("/")
WHISPER_API_KEY = os.environ.get("WHISPER_API_KEY", "")
TIMEOUT_SECONDS = float(os.environ.get("WHISPER_TIMEOUT", "3600"))  # lange Dateien

AUDIO_EXTENSIONS = {
    ".mp3", ".wav", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac", ".wma", ".amr",
    ".webm", ".mp4", ".m4v", ".mov", ".mkv", ".avi", ".mpeg", ".mpg", ".3gp",
}

mcp = FastMCP("whisper")


@mcp.tool()
async def transcribe(
    file_path: str,
    language: str | None = None,
    response_format: str = "text",
) -> str:
    """Transkribiert eine Audio- oder Videodatei auf dem eigenen Whisper-Server.

    Args:
        file_path: Absoluter Pfad zur Datei auf diesem Computer (mp3, wav, m4a, mp4 ...).
        language: Sprachcode wie "de" oder "en"; leer lassen für Serverstandard.
        response_format: "text", "srt", "vtt", "json" oder "verbose_json" (mit Zeitstempeln).
    """
    path = Path(file_path).expanduser()
    if not path.is_file():
        return f"Datei nicht gefunden: {path}"
    if path.suffix.lower() not in AUDIO_EXTENSIONS:
        return f"Keine Audio-/Videodatei (erlaubt: {', '.join(sorted(AUDIO_EXTENSIONS))}): {path}"

    data = {"model": "whisper-1", "response_format": response_format}
    if language:
        data["language"] = language
    headers = {"Authorization": f"Bearer {WHISPER_API_KEY}"} if WHISPER_API_KEY else {}

    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            with path.open("rb") as f:
                resp = await client.post(
                    f"{WHISPER_URL}/v1/audio/transcriptions",
                    headers=headers,
                    data=data,
                    files={"file": (path.name, f)},
                )
    except httpx.TimeoutException:
        return f"Zeitüberschreitung nach {TIMEOUT_SECONDS:.0f} s – Datei zu lang oder Server ausgelastet (WHISPER_TIMEOUT erhöhen)."
    except httpx.HTTPError as e:
        return f"Server nicht erreichbar ({WHISPER_URL}): {e}"

    if resp.status_code != 200:
        return f"Fehler vom Whisper-Server ({resp.status_code}): {resp.text[:500]}"
    return resp.text


@mcp.tool()
async def whisper_status() -> str:
    """Prüft, ob der Whisper-Server erreichbar ist, und listet die Modelle."""
    headers = {"Authorization": f"Bearer {WHISPER_API_KEY}"} if WHISPER_API_KEY else {}
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(f"{WHISPER_URL}/v1/models", headers=headers)
        return f"{resp.status_code}: {resp.text[:1000]}"
    except httpx.HTTPError as e:
        return f"Server nicht erreichbar ({WHISPER_URL}): {e}"


if __name__ == "__main__":
    mcp.run()
