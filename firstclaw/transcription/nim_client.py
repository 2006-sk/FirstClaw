"""NVIDIA NIM ASR API client. NVIDIA-only, no Wispr. Batch transcription via integrate.api.nvidia.com."""

from __future__ import annotations

import io
from typing import Any, Optional

import httpx

# NVIDIA NIM speech endpoint (batch); model names from NGC/catalog
NIM_BASE = "https://integrate.api.nvidia.com/v1"
# Nemotron ASR streaming model ID; fallback to parakeet if NIM only has that
MODEL_NEMOTRON_ASR = "nvidia/nemotron-speech-streaming-en-0.6b"
MODEL_PARAKET_FALLBACK = "nvidia/parakeet-tdt-0.6b-v2"


class NIMTranscriptionResult:
    """Result from NIM transcription call."""

    def __init__(
        self,
        text: str,
        confidence: float = 0.9,
        word_timestamps: Optional[list[dict[str, Any]]] = None,
        duration_ms: float = 0.0,
    ):
        self.text = (text or "").strip()
        self.confidence = max(0.0, min(1.0, confidence))
        self.word_timestamps = word_timestamps or []
        self.duration_ms = duration_ms


class NIMClient:
    """Client for NVIDIA NIM batch ASR. Sends WAV 16kHz mono, returns transcript."""

    def __init__(
        self,
        api_key: str,
        base_url: str = NIM_BASE,
        model: str = MODEL_PARAKET_FALLBACK,
        timeout: float = 30.0,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def transcribe(
        self,
        audio_wav_bytes: bytes,
        language: str = "en",
    ) -> NIMTranscriptionResult:
        """
        Send WAV audio (16 kHz mono preferred) to NIM, get back text.
        Uses multipart/form-data with file and model.
        """
        url = f"{self.base_url}/audio/transcriptions"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        # NIM often expects file + model in form
        files = {"file": ("audio.wav", io.BytesIO(audio_wav_bytes), "audio/wav")}
        data = {"model": self.model}
        if language:
            data["language"] = language

        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(url, headers=headers, files=files, data=data)

        if resp.status_code != 200:
            raise RuntimeError(
                f"NIM ASR request failed: {resp.status_code} body={resp.text[:500]}"
            )

        out = resp.json()
        # Handle different response shapes (list of segments vs single text)
        text = ""
        confidence = 0.9
        word_timestamps: list[dict[str, Any]] = []

        if isinstance(out, dict):
            text = out.get("text") or out.get("transcript") or ""
            confidence = float(out.get("confidence", 0.9))
            word_timestamps = out.get("word_timestamps") or out.get("words") or []
        elif isinstance(out, list) and out:
            # Some APIs return [{"text": "..."}, ...]
            parts = []
            for item in out:
                if isinstance(item, dict):
                    parts.append(item.get("text", ""))
            text = " ".join(parts)

        if not text and isinstance(out, str):
            text = out

        duration_ms = 0.0
        if audio_wav_bytes[:4] == b"RIFF" and len(audio_wav_bytes) > 44:
            # Approximate from WAV header or length: 16kHz mono 16-bit = 32000 bytes/sec
            import struct
            try:
                # bytes 40-43 can be data size in some WAVs
                n_frames = (len(audio_wav_bytes) - 44) // 2
                duration_ms = n_frames / 16.0  # 16kHz
            except Exception:
                duration_ms = (len(audio_wav_bytes) - 44) / 32000.0 * 1000.0

        return NIMTranscriptionResult(
            text=text,
            confidence=confidence,
            word_timestamps=word_timestamps,
            duration_ms=duration_ms,
        )
