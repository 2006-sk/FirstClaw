"""
Emergency guidance assistant backend.
Routing and session layer; Nemotron integration is provided by a separate service module.
"""
from __future__ import annotations

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routes import incident, websocket

app = FastAPI(
    title="Emergency Guidance API",
    description="Backend routing and session layer for incident handling.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(incident.router)
app.include_router(websocket.router)


@app.get("/health")
def health() -> dict[str, str]:
    """Health check for load balancers and monitoring."""
    return {"status": "ok"}
