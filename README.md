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
- **API contracts** — Clear interfaces for transcription services
- **TTS service** — **POST /speak** accepts JSON with text and returns MP3 audio (ElevenLabs) for the frontend to play

The backend currently:

- Runs guardrails and calls the NVIDIA Nemotron API for analysis and next steps
- Maintains session lifecycle (create, update, recover) and conversation memory
- Returns structured guidance: `assistant_message`, `next_step`, `why`, `ask_user`, `dispatcher_summary`, `tts_priority`

**TTS (this repo):** The frontend (or backend) calls **POST /speak** with the assistant message (or any JSON containing text) and receives MP3 audio to play in the UI.

### Main Endpoints

| Method    | Endpoint                      | Purpose                                                                       |
| --------- | ----------------------------- | ----------------------------------------------------------------------------- |
| POST      | `/incident/start`             | Start a new emergency session with an uploaded image and description          |
| POST      | `/incident/{session_id}/event`| Handle user responses (text messages or action events, e.g. "done", "repeat") |
| GET       | `/incident/{session_id}/state`| Return current session state for frontend recovery                            |
| WebSocket | `/incident/{session_id}/audio`| Receive real-time transcript messages and stream back AI guidance steps       |
| POST      | `/speak`                      | **TTS:** send JSON with text → get MP3 for the frontend to play               |
| GET       | `/health`                     | Health check                                                                  |

Session data is stored **in memory**; conversation history is maintained per session for the duration of the process.

---

## Where you get the JSON to send to ElevenLabs (POST /speak)

You need the **assistant message** (or any text) to turn into speech. That JSON comes from the **FirstClaw backend**, not from this TTS service. Two ways to get it:

| Source | How you get the JSON | Then |
|--------|----------------------|------|
| **WebSocket** `ws://{BACKEND_URL}/incident/{session_id}/audio` | The backend **sends** messages to you over this WebSocket (e.g. when the user speaks, backend calls Nemotron and **streams back** the next AI guidance step). Each message from the backend is JSON that typically includes the assistant message / next step. | Take that message (or its `assistant_message` / `content` / `text` field), and send it as the body of **POST {TTS_URL}/speak** to get MP3. |
| **GET** `/incident/{session_id}/state` | You **request** this endpoint; the response body is JSON with the current session state (e.g. latest assistant message, next step, conversation history). | From the response, take the field that holds the text to speak (e.g. `assistant_message` or `next_step`), and send it to **POST {TTS_URL}/speak** to get MP3. |

So: **receive** the JSON from the WebSocket (backend pushes it) or from **GET /incident/{session_id}/state** (you pull it). Then send that JSON (or just the text field) to **POST /speak** on this TTS service to get the MP3 for the UI.

---

## Project Structure

**Backend (FastAPI):**

```
backend/
  main.py              # FastAPI application entry point, loads .env
  routes/               # API route definitions (incident, websocket)
  services/             # Session management, Nemotron integration
  models/               # Request and response schemas (Pydantic)
  utils/                # Configuration helpers
  .env                  # NVIDIA_API_KEY (create from .env.example; do not commit)
  requirements.txt
```

**TTS service (ElevenLabs):**

```
firstclaw/
  api/
    main.py             # FastAPI app (mounts /speak, /health, /test)
    speech.py           # POST /speak — parse JSON → ElevenLabs TTS → MP3
  tts/
    speak.py            # text_to_speech(), _elevenlabs(), _edge_tts() fallback
requirements.txt
run.sh
.env.example
```

---

## Environment Setup

1. **Backend** — Copy or create `backend/.env` with your NVIDIA API key:

   ```
   NVIDIA_API_KEY=nvapi-your-key-here
   ```

   Get a key at [build.nvidia.com](https://build.nvidia.com). Do not commit `.env` (it is in `.gitignore`).

2. **TTS service** — Set `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID` in `.env`. See **TTS_API_KEY.md** if present.

3. **Deployment:** Set the `NVIDIA_API_KEY` environment variable in your host (e.g. Railway, Render); `.env` is for local runs only.

---

## Running the Backend

**Main FirstClaw backend** (from the `backend` directory):

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

The API will be available at **http://127.0.0.1:8000**.

- **Health:** `GET http://127.0.0.1:8000/health`
- **Interactive API docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

**TTS service** (from repo root, if present):

```bash
cp .env.example .env
# Set ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID
./run.sh
```

Or:

```bash
source .venv/bin/activate
export PYTHONPATH=.
uvicorn firstclaw.api.main:app --reload --host 0.0.0.0 --port 8000
```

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

**Text-to-speech:** When the frontend has the assistant message and needs to **play it as speech**, it calls **POST /speak** on the TTS service with that text (or the response JSON). This service returns MP3 for the UI to play.

---

### 3. Frontend Application

The frontend must:

- Capture **images** and **descriptions** and submit them via `POST /incident/start`.
- Connect to the backend **REST APIs** and **WebSocket** for the incident session.
- Stream **transcript messages** through the WebSocket when using voice input.
- Display **step-by-step guidance** returned by the backend (assistant message, next step, optional "why" and "ask_user").

The frontend should render:

- Incident status (type, severity, summaries)
- Current step and assistant messages
- User interaction controls (buttons, text input, voice)

To play the assistant message as speech, the frontend calls **POST {TTS_SERVICE_BASE_URL}/speak** with the assistant text (or full response JSON) and uses the returned MP3 in an `<audio>` element or similar. Do not use localhost in production; set the TTS base URL via env (e.g. `VITE_TTS_URL`, `NEXT_PUBLIC_TTS_URL`).

---

### 4. Text-to-Speech (TTS) ✅

Responses from the backend include **`tts_priority`**: `"urgent"` (for high/critical severity) or `"normal"`. The TTS layer can use this to choose voice speed or tone. **POST /speak** is implemented; set `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID` in `.env`.

---

## Collaboration Notes

- **Nemotron** is implemented; the existing endpoints return live AI responses.
- **WebSocket** — Send JSON in the format above to `/incident/{session_id}/audio`.
- **Frontend** — Use the documented endpoints for start, events, state, and WebSocket audio. For **playing assistant message as speech**, call **POST /speak** on the TTS service (use deployed base URL in production, not localhost).
- **TTS:** Set `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID` in `.env` for human-like voice. See **TTS_API_KEY.md** if present.
