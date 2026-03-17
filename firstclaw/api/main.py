"""FastAPI app: text → speech. Single endpoint POST /speak."""

from pathlib import Path

from dotenv import load_dotenv

_env_path = Path(__file__).resolve().parent.parent.parent / ".env"
load_dotenv(_env_path)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from fastapi.responses import HTMLResponse, RedirectResponse

from firstclaw.api.speech import router as speech_router

_ROOT = Path(__file__).resolve().parent.parent.parent

app = FastAPI(
    title="FirstClaw TTS",
    description="Text-to-speech for FirstClaw: JSON in → MP3 out for the frontend (ElevenLabs / Edge TTS).",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(speech_router)


@app.get("/")
def root():
    """Redirect to the TTS test page."""
    return RedirectResponse(url="/test", status_code=302)


@app.get("/health")
def health():
    """Basic health check."""
    return {"status": "ok"}


@app.get("/health/tts")
def health_tts():
    """Check if TTS (edge_tts) is available. 200 = ready, 503 = install edge-tts."""
    try:
        import edge_tts  # noqa: F401
        return {"status": "ok", "tts": "edge_tts"}
    except ModuleNotFoundError:
        from fastapi.responses import JSONResponse
        return JSONResponse(
            status_code=503,
            content={
                "detail": "edge_tts not installed. Run: pip install edge-tts",
                "fix": "pip install -r requirements.txt",
            },
        )


@app.get("/test", response_class=HTMLResponse)
def test_page():
    """Serve the TTS test page so it runs same-origin with the API (no CORS issues)."""
    html_path = _ROOT / "test_tts.html"
    if not html_path.exists():
        return HTMLResponse("<p>test_tts.html not found</p>", status_code=404)
    return HTMLResponse(html_path.read_text())
