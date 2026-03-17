"""fal.ai Whisper API — hosted speech-to-text. Uses FAL_KEY (e.g. fl-...)."""

from __future__ import annotations

import tempfile
from typing import Any

# fal_client reads FAL_KEY from env; no need to pass key into this module


def transcribe(
    audio_bytes: bytes,
    *,
    task: str = "transcribe",
    language: str | None = None,
) -> dict[str, Any]:
    """
    Transcribe audio via fal.ai Whisper. Requires FAL_KEY in environment.
    Returns dict with 'text', 'language_code', 'words' (empty list).
    """
    import fal_client

    suffix = ".mp3"
    if len(audio_bytes) >= 4:
        if audio_bytes[:4] == b"RIFF":
            suffix = ".wav"
        elif audio_bytes[:4] == b"\x1aE\xdf\xa3":
            suffix = ".webm"

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=True) as f:
        f.write(audio_bytes)
        f.flush()
        # Upload to fal CDN and get URL (required by fal-ai/whisper)
        audio_url = fal_client.upload_file(f.name)

    arguments: dict[str, Any] = {"audio_url": audio_url, "task": task}
    if language:
        arguments["language"] = language

    result = fal_client.run("fal-ai/whisper", arguments=arguments)

    text = (result.get("text") or "").strip()
    inferred = result.get("inferred_languages") or []
    language_code = inferred[0] if inferred else None
    return {
        "text": text,
        "language_code": language_code,
        "words": [],
    }
