"""FirstClaw transcription module. ElevenLabs STT/TTS + optional NIM engine."""

from firstclaw.transcription.schemas import TranscriptEvent, TranscriptionResponse

# Lazy import to avoid loading engine (and heavy deps) until needed
def __getattr__(name):
    if name == "TranscriptionEngine":
        from firstclaw.transcription.engine import TranscriptionEngine
        return TranscriptionEngine
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = ["TranscriptionEngine", "TranscriptEvent", "TranscriptionResponse"]
