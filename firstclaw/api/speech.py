"""
Receive JSON (from your API/GitHub flow) → parse out the text → ElevenLabs TTS → return MP3 for the frontend.
"""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Body
from fastapi.responses import JSONResponse, Response

from firstclaw.tts import text_to_speech

router = APIRouter(tags=["speech"])

# Keys we look for (in order) to find the speakable text in JSON
_TEXT_KEYS = ("text", "content", "message", "output", "response", "body")


def _text_from_value(val: Any) -> Optional[str]:
    if isinstance(val, str) and val.strip():
        return val.strip()
    if isinstance(val, dict):
        for key in _TEXT_KEYS:
            if key in val:
                out = _text_from_value(val[key])
                if out:
                    return out
        for v in val.values():
            out = _text_from_value(v)
            if out:
                return out
    if isinstance(val, list) and val:
        out = _text_from_value(val[0])
        if out:
            return out
    return None


def _text_from_body(body: dict[str, Any]) -> Optional[str]:
    """Parse structured JSON and return the first usable text (top-level or nested)."""
    for key in _TEXT_KEYS:
        if key in body:
            out = _text_from_value(body[key])
            if out:
                return out
    return _text_from_value(body)


@router.post("/speak")
async def speak(body: dict[str, Any] = Body(...)):
    """
    Receive any JSON (e.g. from your API/GitHub flow) → parse out the text
    → ElevenLabs TTS → return MP3 for the frontend.
    """
    text = _text_from_body(body)
    if not text:
        return JSONResponse(
            status_code=400,
            content={
                "detail": "No text found in JSON. We look for top-level or nested: text, content, message, output, response, body.",
            },
        )
    try:
        audio_bytes, media_type, provider = await text_to_speech(text)
    except Exception as e:
        return JSONResponse(
            status_code=502,
            content={"detail": f"TTS failed: {e}"},
        )
    if not audio_bytes:
        return JSONResponse(status_code=400, content={"detail": "Empty text"})
    return Response(
        content=audio_bytes,
        media_type=media_type,
        headers={
            "Content-Disposition": "inline; filename=speech.mp3",
            "X-TTS-Provider": provider,
        },
    )
