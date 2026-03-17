"""FirstClaw transcription engine. NVIDIA-only (NIM or local Nemotron), local filler cleaning. No Wispr."""

from __future__ import annotations

import time
from typing import Literal, Optional

from firstclaw.transcription.audio_utils import audio_bytes_to_wav_16k_mono, duration_ms_from_bytes
from firstclaw.transcription.keyword_scanner import KeywordScanner, parse_keywords_from_env
from firstclaw.transcription.local_cleaner import clean_transcript
from firstclaw.transcription.nim_client import NIMClient, NIMTranscriptionResult
from firstclaw.transcription.schemas import TranscriptEvent

# Minimum confidence below which we still emit but set low_confidence=True
MIN_CONFIDENCE_THRESHOLD = 0.4


class TranscriptionEngine:
    """
    Transcribes audio via NVIDIA NIM (default) or local Nemotron.
    clean_text is produced by local regex filler-word removal (no Wispr).
    """

    def __init__(
        self,
        mode: Literal["nim", "local"] = "nim",
        nvidia_api_key: Optional[str] = None,
        chunk_size_ms: int = 160,
        immediate_keywords: Optional[str] = None,
        delayed_keywords: Optional[str] = None,
        minor_keywords: Optional[str] = None,
    ):
        self.mode = mode
        self.chunk_size_ms = chunk_size_ms
        imm, dly, min_k = parse_keywords_from_env(
            immediate_keywords, delayed_keywords, minor_keywords
        )
        self.keyword_scanner = KeywordScanner(imm, dly, min_k)
        self._nim_client: Optional[NIMClient] = None
        if mode == "nim":
            if not nvidia_api_key:
                raise ValueError("nvidia_api_key required when mode='nim'")
            self._nim_client = NIMClient(api_key=nvidia_api_key)
        elif mode == "local":
            # Lazy-load NeMo to avoid heavy import when using NIM only
            self._local_model = None
        else:
            raise ValueError("mode must be 'nim' or 'local'")

        # Session state: session_id -> { "buffer": bytes, "sequence_num": int, "events": list }
        self._sessions: dict[str, dict] = {}

    async def start_session(self, session_id: str) -> None:
        """Initialize a new incident transcription session."""
        self._sessions[session_id] = {
            "buffer": b"",
            "sequence_num": 0,
            "events": [],
        }

    async def process_audio_chunk(
        self,
        audio_bytes: bytes,
        session_id: str,
    ) -> Optional[TranscriptEvent]:
        """
        Accept a raw audio chunk (e.g. webm/opus from MediaRecorder).
        Returns a TranscriptEvent when a segment is finalized (NIM: after batch), else None.
        """
        if session_id not in self._sessions:
            await self.start_session(session_id)
        sess = self._sessions[session_id]
        sess["buffer"] += audio_bytes

        # For NIM we batch ~1s of audio then transcribe (batch API)
        if self.mode == "nim" and self._nim_client:
            # Flush when we have enough (e.g. ~1s); approximate 32kB ≈ 1s at 16k mono 16-bit
            wav = audio_bytes_to_wav_16k_mono(sess["buffer"])
            if len(wav) < 32000:
                return None
            sess["buffer"] = b""
            result = await _run_sync(self._nim_client.transcribe, wav)
            return self._result_to_event(result, session_id, sess, is_final=True)
        elif self.mode == "local":
            # Local Nemotron streaming would go here; for parity we can also batch with NIM
            return None
        return None

    def _result_to_event(
        self,
        result: NIMTranscriptionResult,
        session_id: str,
        sess: dict,
        is_final: bool = True,
    ) -> TranscriptEvent:
        raw = result.text or ""
        clean = clean_transcript(raw)
        keywords, severity_hint = self.keyword_scanner.scan(clean or raw)
        sess["sequence_num"] += 1
        low = result.confidence < MIN_CONFIDENCE_THRESHOLD
        event = TranscriptEvent(
            event_type="final" if is_final else "partial",
            raw_text=raw,
            clean_text=clean,
            confidence=result.confidence,
            timestamp_ms=int(time.time() * 1000),
            word_timestamps=result.word_timestamps or [],
            session_id=session_id,
            sequence_num=sess["sequence_num"],
            audio_duration_ms=result.duration_ms,
            detected_keywords=keywords,
            severity_hint=severity_hint,
            low_confidence=low,
        )
        sess["events"].append(event)
        return event

    async def end_session(self, session_id: str) -> Optional[TranscriptEvent]:
        """Flush remaining audio, finalize, return last event if any."""
        if session_id not in self._sessions:
            return None
        sess = self._sessions[session_id]
        buf = sess.get("buffer") or b""
        if buf and self._nim_client:
            try:
                wav = audio_bytes_to_wav_16k_mono(buf)
                if len(wav) > 44:
                    result = await _run_sync(self._nim_client.transcribe, wav)
                    ev = self._result_to_event(result, session_id, sess, is_final=True)
                    sess["buffer"] = b""
                    return ev
            except Exception:
                pass
        sess["buffer"] = b""
        return None

    def get_full_transcript(self, session_id: str) -> str:
        """Return concatenated clean_text for all finalized segments in session."""
        if session_id not in self._sessions:
            return ""
        parts = [
            e.clean_text
            for e in self._sessions[session_id].get("events") or []
            if e.clean_text
        ]
        return " ".join(parts).strip()


async def _run_sync(fn, *args, **kwargs):
    """Run a sync function in executor to avoid blocking."""
    import asyncio
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, lambda: fn(*args, **kwargs))
