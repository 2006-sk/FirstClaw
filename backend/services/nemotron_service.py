"""
Nemotron integration interface. Implemented by the AI teammate.
This module defines the contract only; no mock or fake logic.
"""

from typing import Any

# UploadFile from FastAPI for type hint
try:
    from fastapi import UploadFile
except ImportError:
    UploadFile = Any  # type: ignore[misc, assignment]


def analyze_incident(description: str, image: "UploadFile | Any") -> dict[str, Any]:
    """
    Analyze the initial incident (photo + description) and return structured analysis.

    Inputs:
        description: User-provided text description of the incident.
        image: The uploaded image file (FastAPI UploadFile). May be read for vision API.

    Outputs:
        A dict with required fields:
          - incident_type: str
          - severity: str
          - assistant_message: str
          - next_step: str
          - dispatcher_summary: str
          - incident_summary: str
        Optional fields:
          - why: str | None
          - ask_user: str | None

    Raises:
        NotImplementedError: Until the Nemotron integration is implemented.
    """
    raise NotImplementedError(
        "Nemotron integration should be implemented by the AI teammate."
    )


def next_step(session: dict[str, Any]) -> dict[str, Any]:
    """
    Compute the next assistant step given the current session (including conversation).

    Inputs:
        session: Full session dict with keys:
          - id, created_at, incident_input, analysis, conversation, current_step.
          conversation is a list of {"role": "user"|"assistant", "content": str}.

    Outputs:
        A dict with required fields:
          - assistant_message: str
          - next_step: str
        Optional fields:
          - why: str | None
          - ask_user: str | None

    Raises:
        NotImplementedError: Until the Nemotron integration is implemented.
    """
    raise NotImplementedError(
        "Nemotron integration should be implemented by the AI teammate."
    )
