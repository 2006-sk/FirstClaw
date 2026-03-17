"""Local Whisper speech-to-text. No API key — free, runs on your machine."""

from __future__ import annotations

import io
import tempfile
from typing import Any, Optional

# Lazy-load Whisper so the rest of the app works if openai-whisper isn't installed
_whisper_model = None


def _get_model(model_size: str = "base"):
    global _whisper_model
    if _whisper_model is None:
        import whisper
        _whisper_model = whisper.load_model(model_size)
    return _whisper_model


def transcribe(
    audio_bytes: bytes,
    *,
    model_size: str = "base",
    language: Optional[str] = None,
    fp16: bool = True,
) -> dict[str, Any]:
    """
    Transcribe audio using local OpenAI Whisper. No API key.
    Returns dict with 'text', 'language_code', 'words' (empty list for now).
    """
    # Whisper expects a file path; write bytes to a temp file
    suffix = ".mp3"  # works for most uploads; Whisper decodes via ffmpeg
    if audio_bytes[:4] == b"RIFF":
        suffix = ".wav"
    elif audio_bytes[:4] == b"\x1aE\xdf\xa3":
        suffix = ".webm"

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=True) as f:
        f.write(audio_bytes)
        f.flush()
        model = _get_model(model_size)
        result = model.transcribe(
            f.name,
            language=language,
            fp16=fp16,
            word_timestamps=False,
        )

    text = (result.get("text") or "").strip()
    lang = result.get("language")
    return {
        "text": text,
        "language_code": lang,
        "words": [],
    }
