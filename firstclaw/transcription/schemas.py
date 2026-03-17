"""Pydantic schemas for FirstClaw transcription — NVIDIA-only, no Wispr."""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class WordTimestamp(BaseModel):
    """Single word with start/end times in seconds."""

    word: str
    start: float
    end: float


class TranscriptEvent(BaseModel):
    """Emitted for each finalized (or partial) transcript segment. clean_text from local filler removal (NVIDIA-only)."""

    event_type: Literal["partial", "final"]
    raw_text: str = ""  # direct from Nemotron/NIM, unprocessed
    clean_text: str = ""  # after local regex filler-word cleaning
    confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    timestamp_ms: int = 0  # Unix ms when segment finalized
    word_timestamps: list[dict[str, Any]] = Field(default_factory=list)
    session_id: str = ""
    sequence_num: int = 0
    audio_duration_ms: float = 0.0
    detected_keywords: list[str] = Field(default_factory=list)
    severity_hint: Optional[str] = None  # "IMMEDIATE" | "DELAYED" | "MINOR" | None
    low_confidence: bool = False  # True when confidence < 0.4 (panicked speech)

    model_config = {"extra": "forbid"}


class TranscriptionResponse(BaseModel):
    """REST response for POST audio → transcript (for UI)."""

    session_id: str
    full_transcript: str  # concatenated clean_text
    events: list[TranscriptEvent] = Field(default_factory=list)
    severity_hint: Optional[str] = None  # latest/highest from events


class QuickTranscriptionResponse(BaseModel):
    """Simple response for ElevenLabs quick transcription (MP3 → text)."""

    text: str
    language_code: Optional[str] = None
    word_count: int = 0
