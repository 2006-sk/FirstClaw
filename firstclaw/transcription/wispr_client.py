"""Wispr Flow speech-to-text. Requires WISPR_API_KEY. 16kHz WAV, base64."""

from __future__ import annotations

import base64
from typing import Any

import httpx

from firstclaw.transcription.audio_utils import audio_bytes_to_wav_16k_mono

WISPR_URL = "https://platform-api.wisprflow.ai/api/v1/dash/api"


def transcribe(
    audio_bytes: bytes,
    api_key: str,
    *,
    language: list[str] | None = None,
    timeout: float = 60.0,
) -> dict[str, Any]:
    """
    Convert any audio to 16kHz WAV, send to Wispr, return dict with text, detected_language.
    """
    wav = audio_bytes_to_wav_16k_mono(audio_bytes)
    audio_b64 = base64.b64encode(wav).decode("ascii")

    payload: dict[str, Any] = {
        "audio": audio_b64,
        "language": language or ["en"],
        "context": {
            "app": {"type": "other"},
            "dictionary_context": [],
            "textbox_contents": {"before_text": "", "selected_text": "", "after_text": ""},
        },
    }

    with httpx.Client(timeout=timeout) as client:
        r = client.post(
            WISPR_URL,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            json=payload,
        )

    if r.status_code != 200:
        raise RuntimeError(f"Wispr API failed: {r.status_code} — {r.text[:500]}")

    data = r.json()
    text = (data.get("text") or "").strip()
    lang = data.get("detected_language")
    return {
        "text": text,
        "language_code": lang,
        "words": [],
    }
