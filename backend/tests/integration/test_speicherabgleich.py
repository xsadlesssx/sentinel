"""Integrationstest: Verweise aus der Datenbank lesen, verwaiste Objekte entfernen, Audit.

Voraussetzungen wie in test_edge_hinweise_flow.py: SENTINEL_TEST_DATABASE_URL (Laufzeit-Rolle)
und SENTINEL_TEST_OWNER_URL (Besitzer, zum Anlegen der Testdaten).
"""

import asyncio
import os
import secrets
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.datenschutz.speicherabgleich import abgleichen, entfernen_verwaiste, lade_verweise
from app.db.engine import create_engine
from app.edge.device import token_hash
from app.storage import MemoryClipStore

APP_URL = os.getenv("SENTINEL_TEST_DATABASE_URL")
OWNER_URL = os.getenv("SENTINEL_TEST_OWNER_URL")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not (APP_URL and OWNER_URL),
        reason="SENTINEL_TEST_DATABASE_URL und SENTINEL_TEST_OWNER_URL sind nicht gesetzt",
    ),
]


def run[T](coroutine: Any) -> T:
    return asyncio.run(coroutine)


async def _mit_engines(test: Callable[[AsyncEngine, AsyncEngine], Awaitable[None]]) -> None:
    """Legt beide Engines im selben Lauf an und schließt sie dort wieder."""
    assert OWNER_URL is not None and APP_URL is not None
    owner = create_async_engine(OWNER_URL)
    runtime = create_engine(APP_URL)
    try:
        await test(owner, runtime)
    finally:
        await owner.dispose()
        await runtime.dispose()


async def _seed(owner: AsyncEngine, tenant: uuid.UUID, missing: uuid.UUID) -> uuid.UUID:
    """Mandant, Kamera, Gerät und zwei Hinweise: einer mit Objekt, einer ohne (fehlend)."""
    camera, device, hint_ok = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    old = datetime.now(UTC) - timedelta(days=3)
    async with owner.begin() as c:
        await c.execute(
            text("INSERT INTO tenants (id, name) VALUES (:t, :n)"),
            {"t": tenant, "n": f"Abgleich {tenant}"},
        )
        await c.execute(
            text("INSERT INTO cameras (id, tenant_id, name) VALUES (:c, :t, 'Eingang')"),
            {"c": camera, "t": tenant},
        )
        await c.execute(
            text(
                "INSERT INTO edge_devices (id, tenant_id, camera_id, name, token_hash) "
                "VALUES (:d, :t, :c, 'Edge', :h)"
            ),
            {"d": device, "t": tenant, "c": camera, "h": token_hash(secrets.token_urlsafe(32))},
        )
        for hint, key, created in (
            (hint_ok, f"{tenant}/{hint_ok}.snt", datetime.now(UTC)),
            (missing, f"{tenant}/{missing}.snt", old),
        ):
            await c.execute(
                text(
                    "INSERT INTO hints (id, tenant_id, camera_id, device_id, zone_key, hint_type, "
                    "occurred_at, duration_ms, clip_key, created_at) VALUES (:id, :t, :c, :d, "
                    "'links', 'auffaellige_bewegung', :at, 1200, :k, :at)"
                ),
                {"id": hint, "t": tenant, "c": camera, "d": device, "k": key, "at": created},
            )
    return hint_ok


def test_abgleich_und_entfernen_gegen_echte_datenbank() -> None:
    assert APP_URL is not None and OWNER_URL is not None
    tenant_a, tenant_b = uuid.uuid4(), uuid.uuid4()
    missing_a, missing_b = uuid.uuid4(), uuid.uuid4()

    async def scenario(owner: AsyncEngine, runtime: AsyncEngine) -> None:
        hint_ok = await _seed(owner, tenant_a, missing_a)
        hint_ok_b = await _seed(owner, tenant_b, missing_b)
        store = MemoryClipStore()
        await store.put(f"{tenant_a}/{hint_ok}.snt", b"verknuepft")
        await store.put(f"{tenant_b}/{hint_ok_b}.snt", b"verknuepft-b")
        await store.put(f"{tenant_a}/verwaist.snt", b"alt")
        await store.put(f"{tenant_b}/verwaist-b.snt", b"alt")
        # Die Auswertung wird zwei Tage in der Zukunft gerechnet, damit alle Objekte älter sind.
        now = datetime.now(UTC) + timedelta(days=2)
        tenants = [tenant_a, tenant_b]

        objekte = await store.list_objects()
        verweise = await lade_verweise(runtime, tenants)
        ergebnis = abgleichen(objekte, verweise, now, timedelta(hours=24))

        assert ergebnis.verwaist == tuple(
            sorted([f"{tenant_a}/verwaist.snt", f"{tenant_b}/verwaist-b.snt"])
        )
        assert ergebnis.fehlend == tuple(
            sorted([f"{tenant_a}/{missing_a}.snt", f"{tenant_b}/{missing_b}.snt"])
        )
        assert ergebnis.referenziert == 2

        geloescht, fehlgeschlagen = await entfernen_verwaiste(
            runtime, store, tenants, list(ergebnis.verwaist)
        )
        assert (geloescht, fehlgeschlagen) == (2, 0)
        assert f"{tenant_a}/{hint_ok}.snt" in store
        assert f"{tenant_a}/verwaist.snt" not in store

        async with owner.connect() as c:
            anzahl = (
                await c.execute(
                    text(
                        "SELECT count(*) FROM audit_log "
                        "WHERE action = 'speicher.verwaist_entfernt' "
                        "AND tenant_id = :t AND payload->>'anzahl' = '1'"
                    ),
                    {"t": tenant_a},
                )
            ).scalar_one()
        assert anzahl == 1

    run(_mit_engines(scenario))


def test_unbekannter_mandant_wird_nicht_geloescht() -> None:
    assert APP_URL is not None
    store = MemoryClipStore()
    fremd = f"{uuid.uuid4()}/x.snt"

    async def scenario(owner: AsyncEngine, runtime: AsyncEngine) -> None:
        await store.put(fremd, b"x")
        geloescht, fehlgeschlagen = await entfernen_verwaiste(runtime, store, [], [fremd])
        assert (geloescht, fehlgeschlagen) == (0, 1)
        assert fremd in store

    run(_mit_engines(scenario))
