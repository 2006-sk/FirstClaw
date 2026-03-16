# FirstClaw — Emergency Guidance Assistant

An AI-powered emergency assistance system that guides users step-by-step through critical situations using image analysis and real-time conversation.

---

## Project Overview

**Flow:**

1. A user uploads a photo and description of an emergency situation.
2. The backend sends this information to an AI model (Nemotron) for analysis.
3. Nemotron identifies the incident and returns the first guidance step.
4. The backend creates a session and stores the conversation state.
5. The user can then interact through voice or button inputs.
6. The backend continuously sends updated context to Nemotron to generate the next step.
7. The system guides the user step-by-step until help arrives.

---

## What Has Been Implemented

The following components are **complete**:

- **Routing layer** — REST and WebSocket endpoints for incident lifecycle and events
- **Session management** — In-memory session store with conversation history
- **WebSocket communication** — Real-time handling of transcript messages
- **API contracts** — Clear interfaces for the AI (Nemotron) and transcription services

The backend currently manages:

- Session lifecycle (create, update, recover)
- Request routing to the correct handlers
- Conversation memory (user and assistant messages)
- Communication between the routing layer and external services

### Main Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `POST` | `/incident/start` | Start a new emergency session with an uploaded image and description |
| `POST` | `/incident/{session_id}/event` | Handle user responses (text messages or action events, e.g. "done", "repeat") |
| `GET` | `/incident/{session_id}/state` | Return current session state for frontend recovery |
| `WebSocket` | `/incident/{session_id}/audio` | Receive real-time transcript messages and stream back AI guidance steps |

Session data is stored **in memory**; conversation history is maintained per session for the duration of the process.

---

## Project Structure

```
backend/
  main.py              # FastAPI application entry point
  routes/               # API route definitions (incident, websocket)
  services/            # Session management and service interfaces
  models/               # Request and response schemas (Pydantic)
  utils/                # Configuration helpers
  requirements.txt
```

---

## Teammate Responsibilities

### 1. Nemotron Integration

**Location:** `services/nemotron_service.py`

The Nemotron service must:

- Accept an **image** and **description** for the initial incident analysis.
- Return **structured emergency guidance data** (incident type, severity, assistant message, next step, dispatcher summary, incident summary, and optional fields such as `why` and `ask_user`).
- Implement **next-step generation** that takes the full session (including conversation history) and returns the next assistant message and step.

The backend expects specific function signatures and response shapes; implement the existing stubs so the routing layer can call them without changes. See the docstrings in `nemotron_service.py` for expected inputs and outputs.

---

### 2. Speech Transcription Service

The transcription component must:

- Accept **audio** from the frontend (e.g. from microphone or stream).
- Convert **speech to text**.
- Send transcript messages to the backend **WebSocket** endpoint: `/incident/{session_id}/audio`.

Transcript messages must follow this format:

```json
{
  "type": "transcript",
  "text": "user spoken message"
}
```

The backend will append these as user messages, call the Nemotron service for the next step, and send the assistant response back over the same WebSocket.

---

### 3. Frontend Application

The frontend must:

- Capture **images** and **descriptions** and submit them via `POST /incident/start`.
- Connect to the backend **REST APIs** and **WebSocket** for the incident session.
- Stream **transcript messages** through the WebSocket when using voice input.
- Display **step-by-step guidance** returned by the backend (assistant message, next step, optional “why” and “ask_user”).

The frontend should render:

- Incident status (type, severity, summaries)
- Current step and assistant messages
- User interaction controls (buttons, text input, voice)

---

## Running the Backend

From the `backend` directory:

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

The API will be available at `http://127.0.0.1:8000`.

**Interactive API documentation:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

---

## Collaboration Notes

The routing layer is designed so that teammates only need to implement their components **without modifying** the routing logic.

**Integration points:**

- **`services/nemotron_service.py`** — Implement `analyze_incident()` and `next_step()` to replace the current stubs.
- **WebSocket transcript messages** — Ensure the transcription pipeline sends JSON in the format above to `/incident/{session_id}/audio`.
- **Frontend API calls** — Use the documented endpoints for start, events, state, and WebSocket audio.

Once the Nemotron integration is implemented, the existing endpoints will return live AI responses instead of `501 Not Implemented`.
