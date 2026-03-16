"""Services package."""

from services.session_manager import SessionManager, session_manager

# Expose nemotron_service module for routes (import as: from services import nemotron_service)
import services.nemotron_service as nemotron_service  # noqa: E402

__all__ = ["SessionManager", "session_manager", "nemotron_service"]
