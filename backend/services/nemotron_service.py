"""
Nemotron integration for Shadow Surgeon.
Turn 1: analyze incident (image + description). Turn 2+: next step with conversation memory.
Uses NVIDIA Nemotron vision model; conversation history stored in session analysis.
"""

import json
import os
import re
import uuid
from typing import Any

from openai import OpenAI

# Optional: FastAPI UploadFile for type hint
try:
    from fastapi import UploadFile
except ImportError:
    UploadFile = Any  # type: ignore[misc, assignment]

# ---------------------------------------------------------------------------
# Config and client
# ---------------------------------------------------------------------------

NVIDIA_API_KEY = os.environ.get("NVIDIA_API_KEY", "")
BASE_URL = "https://integrate.api.nvidia.com/v1"
MODEL = "nvidia/llama-3.1-nemotron-nano-vl-8b-v1"

nvidia_client: OpenAI | None = None

def _get_client() -> OpenAI:
    if not NVIDIA_API_KEY:
        raise RuntimeError("NVIDIA_API_KEY is not set; cannot call Nemotron.")
    global nvidia_client
    if nvidia_client is None:
        nvidia_client = OpenAI(base_url=BASE_URL, api_key=NVIDIA_API_KEY)
    return nvidia_client

# ---------------------------------------------------------------------------
# Session history is stored inside session["analysis"]["_nemotron_history"]
# ---------------------------------------------------------------------------

BLOCK_KEYWORDS = [
    "self-harm", "suicide", "weapon", "gun", "bomb",
]

SYSTEM_PROMPT = """You are an emergency first-aid AI in a real trauma situation. A bystander has sent a photo and a short description.

Your job:
1. Identify the incident or injury type from the photo and description.
2. Estimate severity as exactly one of: low, moderate, high, critical, or none (lowercase). Use "none" if the image does not show an emergency.
3. Write message_to_user: an immediate, calm, plain-language message telling the bystander what to do RIGHT NOW. Use short sentences. No bullet points, no numbers, no markdown or asterisks. This will be read aloud by text-to-speech.
4. Write next_step: the single most important next action in one short sentence.
5. Write why: one sentence explaining why that step matters, so the bystander trusts and complies. Short and clear.
6. Write ask_user: a short follow-up question so the bystander can report back after doing the step (e.g. "Tell me when you have done that" or "Is the bleeding slowing down?"). No bullets or markdown.
7. Write dispatcher_summary: a clinical summary in under 60 words for emergency dispatch. Abbreviations and clinical language are fine here; this is not read aloud.
8. Always tell the bystander to call 911 in message_to_user.
9. This is an ongoing conversation; you will receive follow-up messages with updates.

Return ONLY valid JSON, no markdown fences and no preamble. Use these exact keys: "incident_type", "severity", "message_to_user", "next_step", "why", "ask_user", "dispatcher_summary"."""

FOLLOWUP_SYSTEM_PROMPT = """You are continuing an active emergency first-aid session. You already know the incident; do not re-describe it from scratch. The bystander has sent a follow-up update.

1. In message_to_user: acknowledge what they just said and keep them calm. Short sentences. No bullet points or markdown; this is read aloud.
2. Give ONE clear next action in next_step.
3. Explain why in one sentence (why).
4. End with a short question in ask_user to keep the conversation going.
5. Update dispatcher_summary only if the situation has materially changed.
6. If the situation is worse (e.g. stopped breathing, unconscious, more bleeding), escalate severity immediately.
Return ONLY valid JSON with the same keys: "incident_type", "severity", "message_to_user", "next_step", "why", "ask_user", "dispatcher_summary". No markdown fences, no preamble."""


def _guardrail_text(context: str) -> str | None:
    """Return block reason if context contains block keywords, else None."""
    if not context or not context.strip():
        return None
    lower = context.strip().lower()
    for kw in BLOCK_KEYWORDS:
        if kw in lower:
            return f"Blocked: context contains sensitive keyword related to '{kw}'"
    return None


def _image_upload_to_data_uri(image: "UploadFile | Any") -> str:
    """Read upload, resize to max 1024px, convert to JPEG, return data URI."""
    try:
        from PIL import Image
        import io
    except ImportError:
        raise RuntimeError("Pillow is required for image processing. pip install Pillow")
    raw = image.file.read()
    if not raw:
        raise ValueError("Empty image file")
    img = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = img.size
    if max(w, h) > 1024:
        ratio = 1024 / max(w, h)
        new_size = (int(w * ratio), int(h * ratio))
        img = img.resize(new_size, Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    b64 = __import__("base64").b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def _build_initial_message(image_data_uri: str, context: str) -> list[dict[str, Any]]:
    return [
        {"type": "image_url", "image_url": {"url": image_data_uri}},
        {"type": "text", "text": context},
    ]


def _parse_response(raw: str) -> dict[str, Any]:
    """Strip markdown fences, parse JSON; fallback to first {...} block."""
    text = raw.strip()
    text = re.sub(r"^\s*```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```\s*$", "", text)
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
    raise ValueError(f"Could not parse model output as JSON. First 200 chars: {raw[:200]!r}")


def _append_location(data: dict[str, Any], location: str | None) -> dict[str, Any]:
    if location and location.strip():
        data["dispatcher_summary"] = (data.get("dispatcher_summary") or "") + f" Location: {location.strip()}."
    return data


def _tts_priority(severity: str) -> str:
    sev = (severity or "").lower()
    if sev in ("high", "critical"):
        return "urgent"
    return "normal"


def _blocked_response(block_reason: str, request_id: str) -> dict[str, Any]:
    return {
        "incident_type": "n/a",
        "severity": "blocked",
        "assistant_message": "This request cannot be processed. Please contact emergency services directly.",
        "next_step": "",
        "dispatcher_summary": "",
        "incident_summary": "n/a",
        "why": None,
        "ask_user": None,
        "block_reason": block_reason,
        "request_id": request_id,
        "tts_priority": "normal",
        "_nemotron_history": [],
    }


def analyze_incident(description: str, image: "UploadFile | Any") -> dict[str, Any]:
    """
    Analyze the initial incident (photo + description). Runs guardrails, calls Nemotron,
    returns structured analysis and stores conversation history for next_step.
    """
    request_id = uuid.uuid4().hex[:8]
    print(f"[{request_id}] Turn 1 called")

    if not NVIDIA_API_KEY:
        raise RuntimeError("NVIDIA_API_KEY is not set; cannot call Nemotron.")

    reason = _guardrail_text(description)
    if reason is not None:
        print(f"[{request_id}] Guardrail blocked: {reason}")
        return _blocked_response(reason, request_id)

    image_data_uri = _image_upload_to_data_uri(image)
    history: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": _build_initial_message(image_data_uri, description)},
    ]

    print(f"[{request_id}] Before API call, turn 1")
    client = _get_client()
    resp = client.chat.completions.create(
        model=MODEL,
        messages=history,
        max_tokens=800,
        temperature=0.1,
    )
    raw = (resp.choices[0].message.content or "").strip()
    print(f"[{request_id}] After response, first 120 chars: {raw[:120]!r}")

    data = _parse_response(raw)
    _append_location(data, None)  # location not in current API

    # Map spec keys to route keys
    message_to_user = data.get("message_to_user") or data.get("assistant_message") or ""
    next_step_text = data.get("next_step") or ""
    why = data.get("why")
    ask_user = data.get("ask_user")
    dispatcher_summary = data.get("dispatcher_summary") or ""
    incident_type = data.get("incident_type") or ""
    severity = (data.get("severity") or "none").lower()
    incident_summary = data.get("incident_summary") or dispatcher_summary.split(".")[0].strip() or incident_type

    history.append({"role": "assistant", "content": raw})

    out: dict[str, Any] = {
        "incident_type": incident_type,
        "severity": severity,
        "assistant_message": message_to_user,
        "next_step": next_step_text,
        "dispatcher_summary": dispatcher_summary,
        "incident_summary": incident_summary,
        "why": why,
        "ask_user": ask_user,
        "request_id": request_id,
        "tts_priority": _tts_priority(severity),
        "_nemotron_history": history,
    }
    if data.get("block_reason"):
        out["block_reason"] = data["block_reason"]
    return out


def next_step(session: dict[str, Any]) -> dict[str, Any]:
    """
    Compute the next assistant step given the current session (including conversation).
    Uses _nemotron_history from session["analysis"] and appends the latest user message.
    """
    request_id = uuid.uuid4().hex[:8]
    session_id = session.get("id", "")
    conversation = session.get("conversation") or []
    analysis = session.get("analysis") or {}
    history: list[dict[str, Any]] = list(analysis.get("_nemotron_history") or [])

    if not history:
        # First time next_step after analyze_incident should have history; if not, build minimal
        turn = len(conversation) + 1
        print(f"[{request_id}] next_step session_id={session_id} turn~{turn} (no prior history)")
        return {
            "assistant_message": "Please describe what you see or what has happened so I can guide you.",
            "next_step": "Describe the situation.",
            "why": None,
            "ask_user": "What is the current situation?",
            "tts_priority": "normal",
        }

    # Last user message
    last_user = None
    for m in reversed(conversation):
        if m.get("role") == "user":
            last_user = m.get("content") or ""
            break
    if last_user is None:
        last_user = "What should I do next?"

    user_content: list[dict[str, Any]] = [{"type": "text", "text": last_user}]
    history.append({"role": "user", "content": user_content})

    # Follow-up: prepend follow-up system context
    messages = [{"role": "system", "content": FOLLOWUP_SYSTEM_PROMPT}, *history]

    print(f"[{request_id}] next_step session_id={session_id} turn (history length)={len(history)}")
    client = _get_client()
    resp = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        max_tokens=600,
        temperature=0.1,
    )
    raw = (resp.choices[0].message.content or "").strip()
    print(f"[{request_id}] After next_step response, first 120 chars: {raw[:120]!r}")

    data = _parse_response(raw)
    history.append({"role": "assistant", "content": raw})

    # Persist updated history back into session (mutate so session_manager has it)
    if "analysis" not in session:
        session["analysis"] = {}
    session["analysis"]["_nemotron_history"] = history

    message_to_user = data.get("message_to_user") or data.get("assistant_message") or ""
    next_step_text = data.get("next_step") or ""
    severity = (data.get("severity") or "").lower()

    return {
        "assistant_message": message_to_user,
        "next_step": next_step_text,
        "why": data.get("why"),
        "ask_user": data.get("ask_user"),
        "tts_priority": _tts_priority(severity),
    }
