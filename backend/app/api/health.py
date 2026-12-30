"""Liveness- und Readiness-Endpunkte für Container-Orchestrierung und Monitoring."""

from typing import Any

import structlog
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.config import get_settings

router = APIRouter(tags=["health"])
log = structlog.get_logger()


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    """Liveness: der Prozess läuft."""
    return {"status": "ok"}


@router.get("/readyz")
async def readyz(request: Request) -> JSONResponse:
    """Readiness: der Dienst kann Anfragen bearbeiten."""
    settings = get_settings()
    engine = getattr(request.app.state, "engine", None)
    checks: dict[str, Any] = {}

    if engine is None:
        checks["database"] = "not_configured"
        ready = settings.environment != "production"
    else:
        try:
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
            checks["database"] = "ok"
            ready = True
        except Exception as exc:
            log.error("readiness_db_failed", exc_type=type(exc).__name__)
            checks["database"] = "error"
            ready = False

    return JSONResponse(
        {"status": "ok" if ready else "unavailable", "checks": checks},
        status_code=200 if ready else 503,
    )
