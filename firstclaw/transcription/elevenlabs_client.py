"""ElevenLabs Speech-to-Text — quick transcription from MP3/audio. No GPU required."""

from __future__ import annotations

import io
from typing import Any, Optional

import httpx

ELEVENLABS_STT_URL = "https://api.elevenlabs.io/v1/speech-to-text"
MODEL_ID = "scribe_v2"  # best quality; use scribe_v1 for faster/cheaper


def transcribe(
    audio_bytes: bytes,
    api_key: str,
    *,
    filename: str = "audio.mp3",
    model_id: str = MODEL_ID,
    language_code: Optional[str] = None,
    no_verbatim: bool = True,
    timeout: float = 120.0,
) -> dict[str, Any]:
    """
    Send audio to ElevenLabs STT; returns dict with 'text' and optionally 'words'.
    Accepts MP3, WAV, webm, etc. — no conversion needed.
    """
    headers = {"xi-api-key": api_key}
    files = {"file": (filename, io.BytesIO(audio_bytes), "application/octet-stream")}
    data: dict[str, Any] = {"model_id": model_id}
    if language_code:
        data["language_code"] = language_code
    if no_verbatim:
        data["no_verbatim"] = "true"

    with httpx.Client(timeout=timeout) as client:
        r = client.post(ELEVENLABS_STT_URL, headers=headers, files=files, data=data)

    if r.status_code != 200:
        raise RuntimeError(f"ElevenLabs STT failed: {r.status_code} — {r.text[:500]}")

    out = r.json()
    # Single transcript: { text, words, language_code, ... }
    if isinstance(out, dict) and "text" in out:
        return out
    # Multichannel returns { transcripts: [...] }
    if isinstance(out, dict) and "transcripts" in out:
        transcripts = out["transcripts"]
        if not transcripts:
            return {"text": "", "words": []}
        # Merge first channel for simple use
        first = transcripts[0]
        return {
            "text": first.get("text", ""),
            "words": first.get("words", []),
            "language_code": first.get("language_code"),
        }
    return {"text": "", "words": []}


def transcript_text(audio_bytes: bytes, api_key: str, filename: str = "audio.mp3") -> str:
    """Convenience: return only the transcript string."""
    result = transcribe(audio_bytes, api_key, filename=filename)
    return (result.get("text") or "").strip()
