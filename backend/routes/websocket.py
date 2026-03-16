"""
WebSocket route for real-time transcript messages.
"""

import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from models.incident_models import WebSocketAssistantResponse, WebSocketErrorResponse
from services import session_manager
from services import nemotron_service

router = APIRouter(tags=["websocket"])


@router.websocket("/incident/{session_id}/audio")
async def incident_audio_websocket(websocket: WebSocket, session_id: str) -> None:
    """
    Accept transcript messages, append to session, call Nemotron next_step, send response.
    """
    await websocket.accept()

    session = session_manager.get_session(session_id)
    if session is None:
        await _send_error(websocket, "Session not found")
        await websocket.close()
        return

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                await _send_error(websocket, "Invalid JSON")
                continue

            if data.get("type") != "transcript":
                await _send_error(websocket, "Expected message type 'transcript'")
                continue

            text = data.get("text") or ""
            session_manager.append_message(session_id, "user", text)

            # Refresh session reference after append
            session = session_manager.get_session(session_id)
            if session is None:
                await _send_error(websocket, "Session not found")
                break

            try:
                result = await _call_next_step(session)
            except NotImplementedError:
                await _send_error(
                    websocket,
                    "Backend AI integration is not ready.",
                )
                continue
            except Exception as e:
                await _send_error(websocket, f"Error getting next step: {e!s}")
                continue

            next_step_text = result.get("next_step", "")
            assistant_message = result.get("assistant_message", "")
            session_manager.set_current_step(session_id, next_step_text)
            session_manager.append_message(session_id, "assistant", assistant_message)

            response = WebSocketAssistantResponse(
                session_id=session_id,
                assistant_message=assistant_message,
                next_step=next_step_text,
                why=result.get("why"),
                ask_user=result.get("ask_user"),
                tts_priority=result.get("tts_priority") or "normal",
            )
            await websocket.send_json(response.model_dump())

    except WebSocketDisconnect:
        pass
    except Exception as e:
        await _send_error(websocket, f"Unexpected error: {e!s}")
    finally:
        try:
            await websocket.close()
        except Exception:
            pass


async def _call_next_step(session: dict) -> dict:
    """Run sync next_step in thread."""
    import asyncio

    return await asyncio.to_thread(nemotron_service.next_step, session)


async def _send_error(websocket: WebSocket, message: str) -> None:
    """Send a type=error JSON message."""
    payload = WebSocketErrorResponse(message=message).model_dump()
    await websocket.send_json(payload)
