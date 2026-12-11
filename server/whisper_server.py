"""
Schlanker Whisper-Server (faster-whisper) mit OpenAI-kompatibler API.
Endpunkte:  POST /v1/audio/transcriptions   GET /v1/models   GET /health
Konfiguration über /etc/whisper.env (siehe install.sh).
"""

import json
import os
import tempfile
import threading
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import JSONResponse, PlainTextResponse
from faster_whisper import WhisperModel

MODEL = os.environ.get("WHISPER_MODEL", "large-v3-turbo")
LANGUAGE = os.environ.get("WHISPER_LANGUAGE", "de") or None
THREADS = int(os.environ.get("WHISPER_THREADS", str(os.cpu_count() or 4)))
COMPUTE_TYPE = os.environ.get("WHISPER_COMPUTE_TYPE", "int8")
BEAM = int(os.environ.get("WHISPER_BEAM", "5"))
API_KEY = os.environ.get("WHISPER_API_KEY", "")
MODEL_DIR = os.environ.get("WHISPER_MODEL_DIR", "/var/lib/whisper/models")

if LANGUAGE == "auto":
    LANGUAGE = None

model = WhisperModel(
    MODEL, device="cpu", compute_type=COMPUTE_TYPE,
    cpu_threads=THREADS, download_root=MODEL_DIR,
)
# Ein Auftrag nach dem anderen: parallele Jobs würden sich nur die Kerne wegnehmen.
job_lock = threading.Lock()

app = FastAPI(title="whisper")


def check_key(authorization: str | None = Header(default=None)):
    if API_KEY and authorization != f"Bearer {API_KEY}":
        raise HTTPException(status_code=401, detail="Ungültiger API-Schlüssel")


def ts(seconds: float, sep: str) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02}{sep}{ms:03}"


@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL, "threads": THREADS}


@app.get("/v1/models", dependencies=[Depends(check_key)])
def models():
    return {"object": "list", "data": [{"id": "whisper-1", "object": "model", "backend": MODEL}]}


@app.post("/v1/audio/transcriptions", dependencies=[Depends(check_key)])
def transcribe(
    file: UploadFile = File(...),
    model_name: str = Form("whisper-1", alias="model"),
    language: str | None = Form(None),
    response_format: str = Form("json"),
    prompt: str | None = Form(None),
):
    suffix = Path(file.filename or "audio").suffix
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=True) as tmp:
        while chunk := file.file.read(1024 * 1024):
            tmp.write(chunk)
        tmp.flush()
        with job_lock:
            segments, info = model.transcribe(
                tmp.name,
                language=(language or LANGUAGE),
                beam_size=BEAM,
                vad_filter=True,  # überspringt Stille, spart viel Zeit
                initial_prompt=prompt,
            )
            segs = list(segments)

    text = " ".join(s.text.strip() for s in segs).strip()

    if response_format == "text":
        return PlainTextResponse(text)
    if response_format == "srt":
        out = "\n".join(
            f"{i}\n{ts(s.start, ',')} --> {ts(s.end, ',')}\n{s.text.strip()}\n"
            for i, s in enumerate(segs, 1)
        )
        return PlainTextResponse(out)
    if response_format == "vtt":
        out = "WEBVTT\n\n" + "\n".join(
            f"{ts(s.start, '.')} --> {ts(s.end, '.')}\n{s.text.strip()}\n" for s in segs
        )
        return PlainTextResponse(out)
    if response_format == "verbose_json":
        return JSONResponse({
            "task": "transcribe",
            "language": info.language,
            "duration": info.duration,
            "text": text,
            "segments": [
                {"id": i, "start": s.start, "end": s.end, "text": s.text.strip()}
                for i, s in enumerate(segs)
            ],
        })
    return JSONResponse({"text": text})
