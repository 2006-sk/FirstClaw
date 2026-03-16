"""
In-memory session store for emergency guidance sessions.
No database; sessions are lost on restart.
"""

import uuid
from datetime import datetime, timezone
from typing import Any

# Type alias for the analysis dict returned by Nemotron
AnalysisDict = dict[str, Any]


class SessionManager:
    """
    In-memory session store. Thread-safe for single-process FastAPI.
    Session structure:
      id, created_at, incident_input, analysis, conversation, current_step
    """

    def __init__(self) -> None:
        self._sessions: dict[str, dict[str, Any]] = {}

    def create_session(
        self,
        description: str,
        image_name: str,
        analysis: AnalysisDict,
    ) -> str:
        """
        Create a new session and return its session_id.
        Appends the initial assistant_message from analysis into conversation.
        """
        session_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        assistant_message = analysis.get("assistant_message", "")
        next_step = analysis.get("next_step", "")

        session: dict[str, Any] = {
            "id": session_id,
            "created_at": now,
            "incident_input": {
                "description": description,
                "image_name": image_name,
            },
            "analysis": analysis,
            "conversation": [
                {"role": "assistant", "content": assistant_message},
            ],
            "current_step": next_step,
        }
        self._sessions[session_id] = session
        return session_id

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        """Return the full session dict or None if not found."""
        return self._sessions.get(session_id)

    def append_message(self, session_id: str, role: str, content: str) -> None:
        """Append a conversation message. Raises KeyError if session not found."""
        session = self._sessions.get(session_id)
        if session is None:
            raise KeyError(f"Session not found: {session_id}")
        session["conversation"].append({"role": role, "content": content})

    def set_current_step(self, session_id: str, step: str) -> None:
        """Update current_step. Raises KeyError if session not found."""
        session = self._sessions.get(session_id)
        if session is None:
            raise KeyError(f"Session not found: {session_id}")
        session["current_step"] = step

    def get_safe_state(self, session_id: str) -> dict[str, Any] | None:
        """
        Return a session-safe state for GET /state and frontend recovery.
        Returns None if session not found.
        """
        session = self._sessions.get(session_id)
        if session is None:
            return None
        analysis = session.get("analysis") or {}
        return {
            "session_id": session["id"],
            "incident_type": analysis.get("incident_type", ""),
            "severity": analysis.get("severity", ""),
            "incident_summary": analysis.get("incident_summary", ""),
            "dispatcher_summary": analysis.get("dispatcher_summary", ""),
            "current_step": session.get("current_step", ""),
            "conversation": list(session.get("conversation", [])),
        }


# Singleton used by routes
session_manager = SessionManager()
