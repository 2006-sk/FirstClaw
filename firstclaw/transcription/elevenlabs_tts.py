"""ElevenLabs Text-to-Speech — text in, audio (MP3) out. Same API key as STT."""

from __future__ import annotations

from typing import Optional

import httpx

ELEVENLABS_TTS_BASE = "https://api.elevenlabs.io/v1/text-to-speech"
# Default: Rachel. Free tier cannot use library voices via API (402).
# Set ELEVENLABS_VOICE_ID to your own cloned voice ID from elevenlabs.io to use TTS on free.
DEFAULT_VOICE_ID = "21m00Tcm4TlvDq8ikWAM"
DEFAULT_MODEL = "eleven_multilingual_v2"
DEFAULT_OUTPUT_FORMAT = "mp3_44100_128"


def synthesize(
    text: str,
    api_key: str,
    *,
    voice_id: str = DEFAULT_VOICE_ID,
    model_id: str = DEFAULT_MODEL,
    output_format: str = DEFAULT_OUTPUT_FORMAT,
    timeout: float = 60.0,
) -> bytes:
    """
    Convert text to speech. Returns raw audio bytes (MP3 by default).
    Uses the same xi-api-key as ElevenLabs STT.
    """
    if not text or not text.strip():
        return b""
    url = f"{ELEVENLABS_TTS_BASE}/{voice_id}"
    params = {"output_format": output_format}
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
    }
    body = {"text": text.strip(), "model_id": model_id}
    with httpx.Client(timeout=timeout) as client:
        r = client.post(url, headers=headers, params=params, json=body)
    if r.status_code != 200:
        raise RuntimeError(f"ElevenLabs TTS failed: {r.status_code} — {r.text[:500]}")
    return r.content
