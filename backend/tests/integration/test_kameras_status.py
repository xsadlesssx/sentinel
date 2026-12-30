"""Integrationstests: Heartbeat des Edge-Geräts und Kamera-Status für Mitarbeitende.

Voraussetzungen wie in test_edge_hinweise_flow.py: SENTINEL_TEST_DATABASE_URL (Laufzeit-Rolle)
und SENTINEL_TEST_OWNER_URL (Besitzer, zum Anlegen der Testdaten).
"""

import asyncio
import os
import secrets
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.auth.models import AuthenticatedUser
from app.auth.verifier import InvalidTokenError, TokenVerifier
from app.config import get_settings
from app.edge.device import token_hash
from app.main import create_app
from app.storage import MemoryClipStore

APP_URL = os.getenv("SENTINEL_TEST_DATABASE_URL")
OWNER_URL = os.getenv("SENTINEL_TEST_OWNER_URL")
CLIP_KEY = "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8="

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not (APP_URL and OWNER_URL),
        reason="SENTINEL_TEST_DATABASE_URL und SENTINEL_TEST_OWNER_URL sind nicht gesetzt",
    ),
]


class _Users(TokenVerifier):
    """Testverifizierer: Bearer-Token → Nutzer. Ersetzt nur die Keycloak-Prüfung."""

    def __init__(self, users: dict[str, AuthenticatedUser]) -> None:
        self._users = users

    def verify(self, token: str) -> AuthenticatedUser:
        user = self._users.get(token)
        if user is None:
            raise InvalidTokenError("unbekannt")
        return user


@dataclass
class Welt:
    tenant: uuid.UUID
    device_id: uuid.UUID
    device_token: str
    users: dict[str, AuthenticatedUser]


async def _seed() -> Welt:
    assert OWNER_URL is not None
    tenant, camera, device = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    device_token = secrets.token_urlsafe(32)
    subjects = {"mitarbeiter": f"sub-m-{uuid.uuid4()}", "auditor": f"sub-u-{uuid.uuid4()}"}
    ids = {role: uuid.uuid4() for role in subjects}
    engine = create_async_engine(OWNER_URL)
    try:
        async with engine.begin() as c:
            await c.execute(
                text("INSERT INTO tenants (id, name) VALUES (:t, :n)"),
                {"t": tenant, "n": f"Kamerastatus {tenant}"},
            )
            await c.execute(
                text("INSERT INTO cameras (id, tenant_id, name) VALUES (:c, :t, 'Eingang')"),
                {"c": camera, "t": tenant},
            )
            await c.execute(
                text(
                    "INSERT INTO edge_devices (id, tenant_id, camera_id, name, token_hash) "
                    "VALUES (:d, :t, :c, 'Edge 1', :h)"
                ),
                {"d": device, "t": tenant, "c": camera, "h": token_hash(device_token)},
            )
            for role, subject in subjects.items():
                await c.execute(
                    text("INSERT INTO users (id, oidc_subject) VALUES (:id, :s)"),
                    {"id": ids[role], "s": subject},
                )
                await c.execute(
                    text("INSERT INTO memberships (tenant_id, user_id, role) VALUES (:t, :u, :r)"),
                    {"t": tenant, "u": ids[role], "r": role},
                )
    finally:
        await engine.dispose()
    users = {
        f"jwt-{role}": AuthenticatedUser(subject=subjects[role], roles=frozenset({role}))
        for role in subjects
    }
    return Welt(tenant=tenant, device_id=device, device_token=device_token, users=users)


async def _owner_sql(sql: str, params: dict[str, Any]) -> None:
    assert OWNER_URL is not None
    engine = create_async_engine(OWNER_URL)
    try:
        async with engine.begin() as c:
            await c.execute(text(sql), params)
    finally:
        await engine.dispose()


@pytest.fixture
def welt(monkeypatch: pytest.MonkeyPatch) -> Iterator[Welt]:
    monkeypatch.setenv("SENTINEL_DATABASE_URL", APP_URL or "")
    monkeypatch.setenv("SENTINEL_CLIP_KEY", CLIP_KEY)
    monkeypatch.setenv("SENTINEL_ENVIRONMENT", "test")
    get_settings.cache_clear()
    yield asyncio.run(_seed())
    get_settings.cache_clear()


def _client(welt: Welt) -> TestClient:
    return TestClient(create_app(token_verifier=_Users(welt.users), clip_store=MemoryClipStore()))


def _device(welt: Welt) -> dict[str, str]:
    return {"Authorization": f"Device {welt.device_token}"}


def _staff(welt: Welt) -> dict[str, str]:
    return {"Authorization": "Bearer jwt-mitarbeiter"}


def test_heartbeat_wird_im_status_sichtbar(welt: Welt) -> None:
    with _client(welt) as client:
        vorher = client.get("/api/v1/kameras/status", headers=_staff(welt))
        assert vorher.status_code == 200
        assert [k["zustand"] for k in vorher.json()] == ["nie_verbunden"]

        hb = client.post("/api/v1/edge/heartbeat", json={"status": "laeuft"}, headers=_device(welt))
        assert hb.status_code == 204

        nachher = client.get("/api/v1/kameras/status", headers=_staff(welt)).json()
    assert nachher[0]["kamera"] == "Eingang"
    assert nachher[0]["zustand"] == "verbunden"
    assert nachher[0]["letzter_kontakt"] is not None


def test_gemeldete_stoerung_erscheint_als_stoerung(welt: Welt) -> None:
    with _client(welt) as client:
        client.post("/api/v1/edge/heartbeat", json={"status": "stoerung"}, headers=_device(welt))
        zustand = client.get("/api/v1/kameras/status", headers=_staff(welt)).json()[0]["zustand"]
    assert zustand == "stoerung"


def test_stiller_edge_ist_keine_verbindung(welt: Welt) -> None:
    with _client(welt) as client:
        client.post("/api/v1/edge/heartbeat", json={"status": "laeuft"}, headers=_device(welt))
        asyncio.run(
            _owner_sql(
                "UPDATE edge_devices SET last_seen_at = now() - interval '1 hour' WHERE id = :d",
                {"d": welt.device_id},
            )
        )
        zustand = client.get("/api/v1/kameras/status", headers=_staff(welt)).json()[0]["zustand"]
    assert zustand == "keine_verbindung"


def test_widerrufenes_geraet_fehlt_und_meldet_sich_nicht_mehr(welt: Welt) -> None:
    with _client(welt) as client:
        asyncio.run(
            _owner_sql(
                "UPDATE edge_devices SET revoked_at = now() WHERE id = :d",
                {"d": welt.device_id},
            )
        )
        liste = client.get("/api/v1/kameras/status", headers=_staff(welt)).json()
        hb = client.post("/api/v1/edge/heartbeat", json={"status": "laeuft"}, headers=_device(welt))
    assert liste == []
    assert hb.status_code == 401


def test_ungueltige_eingaben_und_fremde_rollen_werden_abgewiesen(welt: Welt) -> None:
    with _client(welt) as client:
        unbekannter_zustand = client.post(
            "/api/v1/edge/heartbeat", json={"status": "kaputt"}, headers=_device(welt)
        )
        zusatzfeld = client.post(
            "/api/v1/edge/heartbeat",
            json={"status": "laeuft", "bild": "x"},
            headers=_device(welt),
        )
        ohne_geraet = client.post("/api/v1/edge/heartbeat", json={"status": "laeuft"})
        ohne_anmeldung = client.get("/api/v1/kameras/status")
        als_auditor = client.get(
            "/api/v1/kameras/status", headers={"Authorization": "Bearer jwt-auditor"}
        )
    assert unbekannter_zustand.status_code == 422
    assert zusatzfeld.status_code == 422
    assert ohne_geraet.status_code == 401
    assert ohne_anmeldung.status_code == 401
    assert als_auditor.status_code == 403
