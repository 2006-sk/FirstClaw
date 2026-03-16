"""
Pydantic models for incident API requests and responses.
"""

from typing import Any, Literal, Optional

from pydantic import BaseModel, model_validator


class ConversationMessage(BaseModel):
    """A single message in the session conversation."""

    role: Literal["user", "assistant"]
    content: str


class EventRequest(BaseModel):
    """
    Request body for POST /incident/{session_id}/event.
    Must contain at least one of: event or message.
    """

    event: Optional[str] = None
    message: Optional[str] = None

    @model_validator(mode="after")
    def at_least_one_field(self) -> "EventRequest":
        if self.event is None and self.message is None:
            raise ValueError("At least one of 'event' or 'message' is required")
        return self


class StartIncidentResponse(BaseModel):
    """Response for POST /incident/start."""

    session_id: str
    incident_type: str
    severity: str
    assistant_message: str
    next_step: str
    dispatcher_summary: str
    incident_summary: str
    tts_priority: Optional[Literal["urgent", "normal"]] = "normal"


class NextStepResponse(BaseModel):
    """Response for POST /incident/{session_id}/event."""

    session_id: str
    assistant_message: str
    next_step: str
    why: Optional[str] = None
    ask_user: Optional[str] = None
    tts_priority: Optional[Literal["urgent", "normal"]] = "normal"


class SessionStateResponse(BaseModel):
    """Response for GET /incident/{session_id}/state."""

    session_id: str
    incident_type: str
    severity: str
    incident_summary: str
    dispatcher_summary: str
    current_step: str
    conversation: list[ConversationMessage]


class WebSocketAssistantResponse(BaseModel):
    """JSON sent over WebSocket after processing a transcript."""

    type: Literal["assistant_step"] = "assistant_step"
    session_id: str
    assistant_message: str
    next_step: str
    why: Optional[str] = None
    ask_user: Optional[str] = None
    tts_priority: Optional[Literal["urgent", "normal"]] = "normal"


class WebSocketErrorResponse(BaseModel):
    """JSON sent over WebSocket on error."""

    type: Literal["error"] = "error"
    message: str
