"""Integrationstest: Keycloak-Anmeldeereignisse ins Audit-Log je Mandant übernehmen.

Voraussetzungen wie in test_speicherabgleich.py: SENTINEL_TEST_DATABASE_URL (Laufzeit-Rolle)
und SENTINEL_TEST_OWNER_URL (Besitzer, zum Anlegen der Testdaten). Die Migrationen bis 0005
müssen eingespielt sein (scripts/test_db.py).
"""

import asyncio
import os
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.auth.anmeldungen import AnmeldungsFehler
from app.auth.anmeldungen_uebernahme import SPERRE, uebernehmen
from app.db.engine import create_engine

APP_URL = os.getenv("SENTINEL_TEST_DATABASE_URL")
OWNER_URL = os.getenv("SENTINEL_TEST_OWNER_URL")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not (APP_URL and OWNER_URL),
        reason="SENTINEL_TEST_DATABASE_URL und SENTINEL_TEST_OWNER_URL sind nicht gesetzt",
    ),
]

NOW = datetime(2026, 12, 30, 9, 0, tzinfo=UTC)
BASIS = int(NOW.timestamp() * 1000)


class _Quelle:
    """Gibt alle Ereignisse auf der ersten Seite zurück, damit der Lauf sie vollständig liest."""

    def __init__(self, roh: list[object]) -> None:
        self._roh = roh

    async def seite(self, datum_ab: Any, erste: int) -> list[object]:
        return self._roh if erste == 0 else []


def _ereignisse(u1: str, u2: str) -> list[object]:
    return [
        {
            "time": BASIS - 4000,
            "type": "LOGIN",
            "userId": u1,
            "sessionId": "sitzung-a",
            "clientId": "sentinel-web",
            "ipAddress": "203.0.113.7",
        },
        {
            "time": BASIS - 3000,
            "type": "LOGIN_ERROR",
            "userId": u1,
            "sessionId": "sitzung-b",
            "clientId": "sentinel-web",
            "error": "invalid_user_credentials",
        },
        {
            "time": BASIS - 2000,
            "type": "LOGIN",
            "userId": u2,
            "sessionId": "sitzung-c",
            "clientId": "sentinel-web",
        },
        {
            "time": BASIS - 1000,
            "type": "LOGIN",
            "sessionId": "sitzung-d",
            "clientId": "sentinel-web",
        },
        {"time": BASIS - 500, "type": "LOGOUT", "userId": u1, "sessionId": "sitzung-a"},
        {"type": "LOGIN", "userId": u1},
    ]


def _lauf(scenario: Callable[[AsyncEngine, AsyncEngine], Awaitable[None]]) -> None:
    assert OWNER_URL is not None and APP_URL is not None

    async def main() -> None:
        owner = create_async_engine(OWNER_URL)
        runtime = create_engine(APP_URL)
        try:
            await scenario(owner, runtime)
        finally:
            await owner.dispose()
            await runtime.dispose()

    asyncio.run(main())


async def _seed_mandant(owner: AsyncEngine, tenant: uuid.UUID) -> None:
    async with owner.begin() as c:
        await c.execute(
            text("INSERT INTO tenants (id, name) VALUES (:t, :n)"),
            {"t": tenant, "n": f"Anmeldungen {tenant}"},
        )


async def _seed_nutzer(owner: AsyncEngine, subject: str, tenants: list[uuid.UUID]) -> None:
    user = uuid.uuid4()
    async with owner.begin() as c:
        await c.execute(
            text("INSERT INTO users (id, oidc_subject) VALUES (:u, :s)"),
            {"u": user, "s": subject},
        )
        for tenant in tenants:
            await c.execute(
                text(
                    "INSERT INTO memberships (tenant_id, user_id, role) "
                    "VALUES (:t, :u, 'mitarbeiter')"
                ),
                {"t": tenant, "u": user},
            )


async def _setze_zeiger(owner: AsyncEngine) -> None:
    async with owner.begin() as c:
        await c.execute(
            text(
                "UPDATE keycloak_ereignis_zeiger SET zeitpunkt_ms = 0, pruefsummen = '{}' "
                "WHERE id = 1"
            )
        )


async def _anmeldezeilen(owner: AsyncEngine, tenant_a: uuid.UUID, tenant_b: uuid.UUID) -> list[Any]:
    async with owner.connect() as c:
        result = await c.execute(
            text(
                "SELECT tenant_id, action, payload::text FROM audit_log "
                "WHERE tenant_id IN (:a, :b) AND action LIKE 'anmeldung.%' ORDER BY id"
            ),
            {"a": tenant_a, "b": tenant_b},
        )
        return list(result.all())


def test_uebernahme_schreibt_je_mandat_und_ist_idempotent() -> None:
    tenant_a, tenant_b = uuid.uuid4(), uuid.uuid4()
    u1, u2 = f"sub-{uuid.uuid4()}", f"sub-{uuid.uuid4()}"

    async def scenario(owner: AsyncEngine, runtime: AsyncEngine) -> None:
        await _seed_mandant(owner, tenant_a)
        await _seed_mandant(owner, tenant_b)
        await _seed_nutzer(owner, u1, [tenant_a, tenant_b])
        await _seed_nutzer(owner, u2, [])
        await _setze_zeiger(owner)
        quelle = _Quelle(_ereignisse(u1, u2))

        erster = await uebernehmen(runtime, quelle, NOW)
        assert (erster.gelesen, erster.ungueltig, erster.neu) == (6, 1, 4)
        assert (erster.eingetragen, erster.schon_erfasst) == (4, 0)
        assert (erster.ohne_mandant, erster.ohne_benutzer) == (1, 1)

        zweiter = await uebernehmen(runtime, quelle, NOW)
        assert (zweiter.neu, zweiter.eingetragen) == (0, 0)

        # Der Lauf war abgebrochen, bevor der Zeiger gesetzt wurde. Der Nachlauf liest alles
        # erneut, darf aber nichts doppelt schreiben.
        await _setze_zeiger(owner)
        dritter = await uebernehmen(runtime, quelle, NOW)
        assert (dritter.eingetragen, dritter.schon_erfasst) == (0, 4)

        zeilen = await _anmeldezeilen(owner, tenant_a, tenant_b)
        assert len(zeilen) == 4
        assert sorted(str(z[0]) for z in zeilen) == sorted(
            [str(tenant_a)] * 2 + [str(tenant_b)] * 2
        )
        for _tenant, _action, payload in zeilen:
            assert "pruefsumme" in payload
            assert "sitzung" not in payload
            assert "203.0.113.7" not in payload
        assert any("invalid_user_credentials" in z[2] for z in zeilen)

    _lauf(scenario)


def test_zweiter_lauf_wird_durch_die_sperre_abgewiesen() -> None:
    async def scenario(owner: AsyncEngine, runtime: AsyncEngine) -> None:
        await _setze_zeiger(owner)
        async with owner.connect() as halter:
            gehalten = (
                await halter.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": SPERRE})
            ).scalar_one()
            await halter.commit()
            assert gehalten is True
            try:
                with pytest.raises(AnmeldungsFehler):
                    await uebernehmen(runtime, _Quelle([]), NOW)
            finally:
                await halter.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": SPERRE})
                await halter.commit()

    _lauf(scenario)
