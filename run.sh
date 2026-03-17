#!/usr/bin/env bash
# Run the TTS server using the project .venv (has edge-tts installed).
cd "$(dirname "$0")"
export PYTHONPATH=.
exec .venv/bin/uvicorn firstclaw.api.main:app --reload --host 0.0.0.0 --port 8000
