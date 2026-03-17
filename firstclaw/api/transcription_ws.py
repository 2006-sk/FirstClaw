"""
FastAPI transcription routes: quick ElevenLabs (MP3 → text) + optional WebSocket/NIM.
"""

from __future__ import annotations

import asyncio
import os
import uuid
from typing import Optional

from fastapi import APIRouter, File, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from firstclaw.transcription.elevenlabs_client import transcribe as elevenlabs_transcribe
from firstclaw.transcription.elevenlabs_tts import synthesize as elevenlabs_synthesize
from firstclaw.transcription.schemas import QuickTranscriptionResponse, TranscriptionResponse
from firstclaw.transcription.whisper_client import transcribe as whisper_transcribe
from firstclaw.transcription.fal_whisper_client import transcribe as fal_whisper_transcribe

router = APIRouter(prefix="/transcription", tags=["transcription"])

# Prefer ElevenLabs when key is set (quick MP3 transcription)
def _use_elevenlabs() -> bool:
    return bool(os.getenv("ELEVENLABS_API_KEY"))


async def _run_sync(fn, *args, **kwargs):
    """Run a sync function in executor so the event loop isn't blocked."""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, lambda: fn(*args, **kwargs))


def _get_engine():
    from firstclaw.transcription.engine import TranscriptionEngine
    mode = os.getenv("TRANSCRIPTION_MODE", "nim")
    key = os.getenv("NVIDIA_API_KEY") or ""
    chunk_ms = int(os.getenv("CHUNK_SIZE_MS", "160"))
    return TranscriptionEngine(
        mode=mode,
        nvidia_api_key=key or None,
        chunk_size_ms=chunk_ms,
        immediate_keywords=os.getenv("IMMEDIATE_KEYWORDS"),
        delayed_keywords=os.getenv("DELAYED_KEYWORDS"),
        minor_keywords=os.getenv("MINOR_KEYWORDS"),
    )


@router.websocket("/ws/transcribe/{session_id}")
async def websocket_transcribe(websocket: WebSocket, session_id: str):
    """
    Client sends raw audio bytes (webm/opus from MediaRecorder).
    Server responds with JSON TranscriptEvent objects as they finalize.
    """
    await websocket.accept()
    engine = _get_engine()
    await engine.start_session(session_id)
    try:
        while True:
            data = await websocket.receive_bytes()
            event = await engine.process_audio_chunk(data, session_id)
            if event:
                await websocket.send_json(event.model_dump())
    except WebSocketDisconnect:
        pass
    finally:
        final = await engine.end_session(session_id)
        if final:
            await websocket.send_json(final.model_dump())
        try:
            await websocket.close()
        except Exception:
            pass


@router.post("/transcribe", response_model=QuickTranscriptionResponse)
async def post_transcribe(audio: UploadFile = File(...)):
    """
    Quick transcription: send MP3 (or any audio) → get text back.
    Uses ElevenLabs when ELEVENLABS_API_KEY is set (recommended). Otherwise falls back to NIM.
    """
    try:
        raw = await audio.read()
    except Exception as e:
        return JSONResponse(
            status_code=400,
            content={"detail": f"Failed to read audio: {e}"},
        )
    if not raw:
        return JSONResponse(
            status_code=400,
            content={"detail": "Empty audio file"},
        )

    # Prefer fal.ai Whisper when FAL_KEY (or WHISPER_API_KEY) is set
    fal_key = os.getenv("FAL_KEY") or os.getenv("WHISPER_API_KEY")
    if fal_key:
        try:
            result = fal_whisper_transcribe(raw)
            text = (result.get("text") or "").strip()
            return QuickTranscriptionResponse(
                text=text,
                language_code=result.get("language_code"),
                word_count=len(result.get("words") or []),
            )
        except Exception as e:
            return JSONResponse(
                status_code=502,
                content={"detail": f"fal Whisper transcription failed: {e}"},
            )

    api_key = os.getenv("ELEVENLABS_API_KEY")
    if api_key:
        filename = audio.filename or "audio.mp3"
        try:
            result = elevenlabs_transcribe(raw, api_key, filename=filename)
        except Exception as e:
            return JSONResponse(
                status_code=502,
                content={"detail": f"ElevenLabs transcription failed: {e}"},
            )
        text = (result.get("text") or "").strip()
        words = result.get("words") or []
        return QuickTranscriptionResponse(
            text=text,
            language_code=result.get("language_code"),
            word_count=len(words),
        )

    # Local Whisper or NIM
    use_whisper = os.getenv("USE_WHISPER", "true").strip().lower() in ("1", "true", "yes")
    if use_whisper:
        try:
            model_size = os.getenv("WHISPER_MODEL", "base")
            result = await _run_sync(whisper_transcribe, raw, model_size=model_size)
            text = (result.get("text") or "").strip()
            return QuickTranscriptionResponse(
                text=text,
                language_code=result.get("language_code"),
                word_count=len(result.get("words") or []),
            )
        except Exception as e:
            return JSONResponse(
                status_code=502,
                content={"detail": f"Whisper transcription failed: {e}"},
            )

    # Fallback: NIM path (needs NVIDIA_API_KEY)
    session_id = str(uuid.uuid4())
    engine = _get_engine()
    await engine.start_session(session_id)
    await engine.process_audio_chunk(raw, session_id)
    await engine.end_session(session_id)
    full = engine.get_full_transcript(session_id)
    return QuickTranscriptionResponse(text=full, word_count=0)


class TTSRequest(BaseModel):
    """Body for POST /speak — text to convert to speech."""

    text: str


@router.post("/speak")
async def post_speak(body: TTSRequest):
    """
    Text-to-speech: send text → get MP3 audio back.
    Uses ELEVENLABS_API_KEY (same key as STT). Optional: ELEVENLABS_VOICE_ID.
    """
    api_key = os.getenv("ELEVENLABS_API_KEY")
    if not api_key:
        return JSONResponse(
            status_code=503,
            content={"detail": "ELEVENLABS_API_KEY not set. Add it to .env for TTS."},
        )
    voice_id = os.getenv("ELEVENLABS_VOICE_ID") or "21m00Tcm4TlvDq8ikWAM"
    try:
        audio_bytes = elevenlabs_synthesize(body.text, api_key, voice_id=voice_id)
    except Exception as e:
        return JSONResponse(
            status_code=502,
            content={"detail": f"ElevenLabs TTS failed: {e}"},
        )
    return Response(
        content=audio_bytes,
        media_type="audio/mpeg",
        headers={"Content-Disposition": "inline; filename=speech.mp3"},
    )
