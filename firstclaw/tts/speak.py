"""
Parse structured JSON → take the text → ElevenLabs TTS → return audio.
If ElevenLabs returns 402 (free tier can't use library voice), fall back to Edge TTS so you still get audio.
"""

from __future__ import annotations

import os


async def text_to_speech(text: str) -> tuple[bytes, str, str]:
    """
    Run text through ElevenLabs TTS. Returns (audio_bytes, media_type, provider).
    provider is "elevenlabs" or "edge_tts". On 402, falls back to Edge TTS.
    """
    text = (text or "").strip()
    if not text:
        return b"", "audio/mpeg", "none"

    api_key = os.getenv("ELEVENLABS_API_KEY")
    if api_key:
        try:
            audio = await _elevenlabs(text, api_key)
            return audio, "audio/mpeg", "elevenlabs"
        except RuntimeError as e:
            err = str(e)
            if "402" in err or "payment_required" in err or "library voices" in err.lower():
                audio = await _edge_tts(text)
                return audio, "audio/mpeg", "edge_tts"
            raise
    audio = await _edge_tts(text)
    return audio, "audio/mpeg", "edge_tts"


async def _elevenlabs(text: str, api_key: str) -> bytes:
    """ElevenLabs TTS."""
    import asyncio
    from firstclaw.transcription.elevenlabs_tts import synthesize

    voice_id = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(
        None,
        lambda: synthesize(text, api_key, voice_id=voice_id),
    )


async def _edge_tts(text: str) -> bytes:
    """Fallback when ElevenLabs 402 (free tier + library voice)."""
    import edge_tts
    voice = os.getenv("EDGE_TTS_VOICE", "en-US-JennyNeural")
    communicate = edge_tts.Communicate(text, voice)
    chunks = []
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio" and chunk.get("data"):
            chunks.append(chunk["data"])
    return b"".join(chunks)
