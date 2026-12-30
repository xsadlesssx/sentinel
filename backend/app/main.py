"""Anwendungsfabrik der Sentinel-Zentrale."""

import re
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from http import HTTPStatus
from typing import Any

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.health import router as health_router
from app.api.me import router as me_router
from app.auth.factory import build_token_verifier
from app.auth.verifier import TokenVerifier
from app.clips_crypto import parse_key
from app.config import get_settings
from app.datenschutz.router import router as datenschutz_router
from app.db.engine import create_engine
from app.edge.ratelimit import RateLimiter
from app.edge.router import router as edge_router
from app.hints.router import router as hints_router
from app.kameras.router import router as kameras_router
from app.notify import HintNotifier, LogNotifier
from app.observability import configure_logging
from app.security import add_security_headers
from app.storage import ClipStore, build_clip_store
from app.wissen.router import router as wissen_router

REQUEST_ID_HEADER = "X-Request-ID"
PROBLEM_MEDIA_TYPE = "application/problem+json"
# Eingehende Request-IDs werden nur akzeptiert, wenn sie harmlos sind (kein Log-Injection).
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
_DEFAULT_DETAIL = {
    404: "Die Ressource wurde nicht gefunden.",
    405: "Diese Methode ist für die Ressource nicht erlaubt.",
}

log = structlog.get_logger()


def problem_response(
    request: Request, status: int, detail: str, extra: dict[str, Any] | None = None
) -> JSONResponse:
    """Antwort im Format RFC 7807 (Problem Details)."""
    # Kein Pfad im Body: Pfade können Eingaben enthalten (z. B. Suchbegriffe).
    # Die request_id reicht zur Zuordnung im Log.
    body: dict[str, Any] = {
        "type": "about:blank",
        "title": _title_for(status),
        "status": status,
        "detail": detail,
        "request_id": getattr(request.state, "request_id", None),
    }
    if extra:
        body.update(extra)
    return JSONResponse(body, status_code=status, media_type=PROBLEM_MEDIA_TYPE)


def _title_for(status: int) -> str:
    try:
        return HTTPStatus(status).phrase
    except ValueError:
        return "Fehler"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    app.state.engine = create_engine(settings.database_url) if settings.database_url else None
    log.info("startup", environment=settings.environment)
    try:
        yield
    finally:
        if app.state.engine is not None:
            await app.state.engine.dispose()
        log.info("shutdown")


def create_app(
    token_verifier: TokenVerifier | None = None,
    clip_store: ClipStore | None = None,
    notifier: HintNotifier | None = None,
) -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="Sentinel Zentrale",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None if settings.environment == "production" else "/docs",
        redoc_url=None,
    )
    # Ohne Verifier (kein OIDC-Issuer konfiguriert) sind geschützte Routen geschlossen.
    app.state.token_verifier = token_verifier or build_token_verifier(settings)
    app.state.settings = settings
    # Clips brauchen Schlüssel und Objektspeicher. Fehlt einer, sind die Clip-Routen geschlossen.
    app.state.clip_key = (
        parse_key(settings.clip_key.get_secret_value()) if settings.clip_key else None
    )
    app.state.clip_store = clip_store if clip_store is not None else build_clip_store(settings)
    app.state.notifier = notifier or LogNotifier()
    app.state.edge_rate_limiter = RateLimiter(settings.edge_rate_limit_per_minute)

    # CORS nur für explizit erlaubte Herkünfte. Keine Cookies, daher allow_credentials=False.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT"],
        allow_headers=["Authorization", "Content-Type", REQUEST_ID_HEADER],
        expose_headers=[REQUEST_ID_HEADER],
        max_age=600,
    )

    app.middleware("http")(add_security_headers)

    @app.middleware("http")
    async def request_id_middleware(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        incoming = request.headers.get(REQUEST_ID_HEADER, "")
        request_id = incoming if _REQUEST_ID_PATTERN.match(incoming) else str(uuid.uuid4())
        request.state.request_id = request_id
        structlog.contextvars.bind_contextvars(request_id=request_id)
        try:
            response = await call_next(request)
        finally:
            structlog.contextvars.unbind_contextvars("request_id")
        response.headers[REQUEST_ID_HEADER] = request_id
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        detail = _DEFAULT_DETAIL.get(exc.status_code, str(exc.detail))
        response = problem_response(request, exc.status_code, detail)
        for name, value in (exc.headers or {}).items():
            response.headers[name] = value
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Eingabewerte werden nicht zurückgegeben, nur Ort und Art des Fehlers.
        errors = [
            {"loc": list(err["loc"]), "msg": err["msg"], "type": err["type"]}
            for err in exc.errors()
        ]
        return problem_response(
            request, 422, "Die Anfrage enthält ungültige Daten.", {"errors": errors}
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        # Kein Pfad und keine Meldung im Log: beides kann personenbezogene Eingaben enthalten.
        log.error("unhandled_exception", exc_type=type(exc).__name__)
        return problem_response(request, 500, "Ein interner Fehler ist aufgetreten.")

    app.include_router(health_router)
    app.include_router(me_router)
    app.include_router(kameras_router)
    app.include_router(edge_router)
    app.include_router(hints_router)
    app.include_router(datenschutz_router)
    app.include_router(wissen_router)
    return app


app = create_app()
