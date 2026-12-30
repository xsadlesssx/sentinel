"""Vertrag der Edge-Schnittstelle und Schutzmechanismen ohne Datenbank."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.auth.models import AuthenticatedUser
from app.auth.verifier import InvalidTokenError, TokenVerifier
from app.edge.ratelimit import RateLimiter
from app.edge.router import EventIn
from app.main import create_app


class _NoUsers(TokenVerifier):
    def __init__(self) -> None:  # noqa: D107 - bewusst ohne Schlüssel
        pass

    def verify(self, token: str) -> AuthenticatedUser:
        raise InvalidTokenError("kein Nutzer in diesem Test")


def _event(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": "5f0c1e2a-9b7d-4c1e-8a22-3f6d1b0e7c11",
        "camera_id": "2a7c4d10-1b2c-4d5e-9f00-112233445566",
        "zone_key": "links",
        "hint_type": "auffaellige_bewegung",
        "occurred_at": datetime(2026, 12, 30, 9, 0, tzinfo=UTC).isoformat(),
        "duration_ms": 1200,
        "overlay": [{"x": 0.1, "y": 0.2, "w": 0.1, "h": 0.2}],
    }
    base.update(overrides)
    return base


def test_event_contract_accepts_technical_payload() -> None:
    assert EventIn.model_validate(_event()).zone_key == "links"


@pytest.mark.parametrize(
    "field",
    ["kleidung", "aussehen", "alter", "geschlecht", "herkunft", "gesicht", "person"],
)
def test_event_contract_rejects_person_attributes(field: str) -> None:
    with pytest.raises(ValidationError):
        EventIn.model_validate(_event(**{field: "rot"}))


def test_event_contract_rejects_naive_time_bad_zone_and_large_overlay() -> None:
    with pytest.raises(ValidationError):
        EventIn.model_validate(_event(occurred_at="2026-12-30T09:00:00"))
    with pytest.raises(ValidationError):
        EventIn.model_validate(_event(zone_key="links/../x"))
    with pytest.raises(ValidationError):
        EventIn.model_validate(_event(overlay=[{"x": 0, "y": 0, "w": 0.1, "h": 0.1}] * 51))


def test_rate_limiter_resets_after_window() -> None:
    now = [0.0]
    limiter = RateLimiter(limit=2, window_seconds=60.0, clock=lambda: now[0])
    assert limiter.allow("gerät") and limiter.allow("gerät")
    assert not limiter.allow("gerät")
    assert limiter.allow("anderes-gerät")
    now[0] = 61.0
    assert limiter.allow("gerät")


def test_device_endpoint_rejects_missing_or_malformed_token_without_database() -> None:
    client = TestClient(create_app(token_verifier=_NoUsers()))
    url = "/api/v1/edge/events"
    assert client.post(url, json=_event()).status_code == 401
    assert (
        client.post(url, json=_event(), headers={"Authorization": "Bearer abc"}).status_code == 401
    )
    short = {"Authorization": "Device kurz"}
    assert client.post(url, json=_event(), headers=short).status_code == 401


def test_security_headers_are_set_on_every_response() -> None:
    client = TestClient(create_app(token_verifier=_NoUsers()))
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert "default-src 'none'" in response.headers["Content-Security-Policy"]


def test_csv_export_neutralises_formula_injection() -> None:
    from app.datenschutz.router import _csv_safe

    assert _csv_safe("=HYPERLINK(1)") == "'=HYPERLINK(1)"
    assert _csv_safe("+1") == "'+1"
    assert _csv_safe("normal") == "normal"
    assert _csv_safe(None) == ""
