# FirstClaw — Emergency Guidance Assistant

An AI-powered emergency assistance system that guides users step-by-step through critical situations using image analysis and real-time conversation.

---

## Project Overview

**Flow:**

1. A user uploads a photo and description of an emergency situation.
2. The backend sends this information to an AI model (NVIDIA Nemotron) for analysis.
3. Nemotron identifies the incident and returns the first guidance step and a dispatcher summary for emergency responders.
4. The backend creates a session and stores the conversation state.
5. The user can then interact through voice or button inputs.
6. The backend sends the full conversation history to Nemotron to generate the next step.
7. The system guides the user step-by-step until help arrives.

---

## What Has Been Implemented

The following components are **complete**:

- **Routing layer** — REST and WebSocket endpoints for incident lifecycle and events
- **Session management** — In-memory session store with conversation history
- **WebSocket communication** — Real-time handling of transcript messages
- **Nemotron integration** — Vision-language model for initial analysis and follow-up steps:
  - **Turn 1:** Image + description → incident type, severity, first-aid steps, dispatcher summary
  - **Turn 2+:** Conversation memory passed to the model for contextual next steps
  - **Guardrails:** Blocks sensitive keywords (e.g. self-harm, weapon) before any API call
  - **TTS support:** Responses include `tts_priority` (`urgent` / `normal`) for text-to-speech

The backend currently:

- Runs guardrails and calls the NVIDIA Nemotron API for analysis and next steps
- Maintains session lifecycle (create, update, recover) and conversation memory
- Returns structured guidance: `assistant_message`, `next_step`, `why`, `ask_user`, `dispatcher_summary`, `tts_priority`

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
  main.py              # FastAPI application entry point, loads .env
  routes/              # API route definitions (incident, websocket)
  services/            # Session management, Nemotron integration
  models/              # Request and response schemas (Pydantic)
  utils/               # Configuration helpers
  .env                 # NVIDIA_API_KEY (create from .env.example; do not commit)
  requirements.txt
```

---

## Environment Setup

1. **Copy or create** `backend/.env` with your NVIDIA API key:

   ```
   NVIDIA_API_KEY=nvapi-your-key-here
   ```

   Get a key at [build.nvidia.com](https://build.nvidia.com). Do not commit `.env` (it is in `.gitignore`).

2. **Deployment:** Set the `NVIDIA_API_KEY` environment variable in your host (e.g. Railway, Render); `.env` is for local runs only.

---

## Running the Backend

From the `backend` directory:

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

The API will be available at `http://127.0.0.1:8000`.

- **Health:** `GET http://127.0.0.1:8000/health`
- **Interactive API docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

---

## Teammate Responsibilities

### 1. Nemotron Integration ✅

**Location:** `services/nemotron_service.py`

**Status:** Implemented. The service:

- **`analyze_incident(description, image)`** — Resizes image (max 1024px), converts to JPEG, sends to NVIDIA Nemotron vision model with a first-aid system prompt. Returns incident type, severity, assistant message, next step, why, ask_user, dispatcher summary, incident summary, and `tts_priority`. Runs guardrails (keyword block, API key check) before calling the API. Stores conversation history for follow-ups.
- **`next_step(session)`** — Loads conversation history from the session, appends the latest user message, calls the model with a follow-up prompt, returns the next assistant message and step. Updates stored history.

The routing layer calls these functions; no changes needed for basic operation.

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

The backend will append these as user messages, call the Nemotron service for the next step, and send the assistant response (including `tts_priority`) back over the same WebSocket.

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

### 4. Text-to-Speech (TTS)

Responses from the backend include **`tts_priority`**: `"urgent"` (for high/critical severity) or `"normal"`. The TTS layer can use this to choose voice speed or tone. No backend changes required.

---

## Collaboration Notes

- **Nemotron** is implemented; the existing endpoints return live AI responses.
- **WebSocket** — Send JSON in the format above to `/incident/{session_id}/audio`.
- **Frontend** — Use the documented endpoints for start, events, state, and WebSocket audio.
