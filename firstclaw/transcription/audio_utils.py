"""Audio format conversion: webm/opus → WAV 16 kHz mono for NVIDIA NIM. No Wispr."""

from __future__ import annotations

import io
from typing import Optional

# pydub for webm/opus; scipy for resampling if needed
try:
    from pydub import AudioSegment
except ImportError:
    AudioSegment = None  # type: ignore

import numpy as np

TARGET_SAMPLE_RATE = 16000
TARGET_CHANNELS = 1
TARGET_DTYPE = np.float32


def _load_webm_or_wav(audio_bytes: bytes) -> "AudioSegment":
    if AudioSegment is None:
        raise RuntimeError("pydub is required for webm/wav conversion. pip install pydub")
    buf = io.BytesIO(audio_bytes)
    # Try webm/opus first (browser MediaRecorder), then wav
    try:
        return AudioSegment.from_file(buf, format="webm")
    except Exception:
        buf.seek(0)
    try:
        return AudioSegment.from_file(buf, format="opus")
    except Exception:
        buf.seek(0)
    return AudioSegment.from_file(buf, format="wav")


def audio_bytes_to_float32_16k_mono(audio_bytes: bytes) -> tuple[np.ndarray, float]:
    """
    Convert raw audio bytes (webm/opus or wav) to 16 kHz mono float32 numpy array.
    Returns (samples, duration_ms).
    """
    seg = _load_webm_or_wav(audio_bytes)
    seg = seg.set_channels(TARGET_CHANNELS)
    seg = seg.set_frame_rate(TARGET_SAMPLE_RATE)
    samples = np.array(seg.get_array_of_samples(), dtype=np.float32) / (2**15)
    duration_ms = len(seg)
    return samples, duration_ms


def audio_bytes_to_wav_16k_mono(audio_bytes: bytes) -> bytes:
    """
    Convert raw audio bytes (webm/opus or wav) to WAV 16 kHz mono 16-bit PCM.
    Used for NIM multipart upload.
    """
    seg = _load_webm_or_wav(audio_bytes)
    seg = seg.set_channels(TARGET_CHANNELS)
    seg = seg.set_frame_rate(TARGET_SAMPLE_RATE)
    out = io.BytesIO()
    seg.export(out, format="wav")
    return out.getvalue()


def duration_ms_from_bytes(audio_bytes: bytes) -> float:
    """Get duration in ms without full conversion."""
    seg = _load_webm_or_wav(audio_bytes)
    return float(len(seg))
