"""
REST routes for incident start, events, and session state.
"""

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from models.incident_models import (
    EventRequest,
    NextStepResponse,
    SessionStateResponse,
    StartIncidentResponse,
)
from services import nemotron_service, session_manager

router = APIRouter(prefix="/incident", tags=["incident"])


@router.post(
    "/start",
    response_model=StartIncidentResponse,
    summary="Start a new emergency session",
)
async def start_incident(
    description: str = Form(..., description="Text description of the incident"),
    image: UploadFile = File(..., description="Photo of the incident"),
) -> StartIncidentResponse:
    """
    Accept photo + description, call Nemotron to analyze, create session, return initial response.
    """
    if not description or not description.strip():
        raise HTTPException(status_code=400, detail="description is required")

    try:
        analysis = await _call_analyze_incident(description, image)
    except NotImplementedError as e:
        raise HTTPException(
            status_code=501,
            detail=str(e) or "Nemotron integration is not implemented yet.",
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected error during incident analysis: {e!s}",
        ) from e

    image_name = image.filename or "unknown.jpg"
    session_id = session_manager.create_session(description, image_name, analysis)

    return StartIncidentResponse(
        session_id=session_id,
        incident_type=analysis.get("incident_type", ""),
        severity=analysis.get("severity", ""),
        assistant_message=analysis.get("assistant_message", ""),
        next_step=analysis.get("next_step", ""),
        dispatcher_summary=analysis.get("dispatcher_summary", ""),
        incident_summary=analysis.get("incident_summary", ""),
        tts_priority=analysis.get("tts_priority") or "normal",
    )


async def _call_analyze_incident(description: str, image: UploadFile) -> dict:
    """Wrapper to run sync Nemotron call in thread so it's non-blocking."""
    import asyncio

    def _run() -> dict:
        return nemotron_service.analyze_incident(description, image)

    return await asyncio.to_thread(_run)


@router.post(
    "/{session_id}/event",
    response_model=NextStepResponse,
    summary="Handle a user event or message after session start",
)
async def incident_event(session_id: str, body: EventRequest) -> NextStepResponse:
    """
    Append user input (event or message) to session, get next step from Nemotron, return response.
    """
    session = session_manager.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    # Build user content from event or message
    if body.event is not None:
        user_content = f"[event: {body.event}]"
    else:
        user_content = body.message or ""

    session_manager.append_message(session_id, "user", user_content)

    try:
        result = await _call_next_step(session)
    except NotImplementedError as e:
        raise HTTPException(
            status_code=501,
            detail=str(e) or "Nemotron integration is not implemented yet.",
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected error getting next step: {e!s}",
        ) from e

    next_step_text = result.get("next_step", "")
    assistant_message = result.get("assistant_message", "")
    session_manager.set_current_step(session_id, next_step_text)
    session_manager.append_message(session_id, "assistant", assistant_message)

    return NextStepResponse(
        session_id=session_id,
        assistant_message=assistant_message,
        next_step=next_step_text,
        why=result.get("why"),
        ask_user=result.get("ask_user"),
        tts_priority=result.get("tts_priority") or "normal",
    )


async def _call_next_step(session: dict) -> dict:
    """Run sync next_step in thread."""
    import asyncio

    return await asyncio.to_thread(nemotron_service.next_step, session)


@router.get(
    "/{session_id}/state",
    response_model=SessionStateResponse,
    summary="Get full session state for recovery",
)
def get_incident_state(session_id: str) -> SessionStateResponse:
    """Return session-safe state; 404 if session does not exist."""
    state = session_manager.get_safe_state(session_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return SessionStateResponse(**state)
