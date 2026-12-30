"""Einrichtung von Mandanten und Zuordnung von Benutzern (app/jobs/admin.py).

Voraussetzungen wie in test_rls.py: Migrationen bis 0002, SENTINEL_TEST_OWNER_URL.
"""

import asyncio
import os
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.config import get_settings
from app.db.engine import create_engine
from app.jobs.admin import AdminError, assign_member, create_tenant, run_list_tenants

OWNER_URL = os.getenv("SENTINEL_TEST_OWNER_URL")
pytestmark = pytest.mark.skipif(not OWNER_URL, reason="SENTINEL_TEST_OWNER_URL fehlt")


def _run[T](action: Callable[[AsyncEngine], Awaitable[T]]) -> T:
    async def wrapper() -> T:
        engine = create_engine(str(OWNER_URL))
        try:
            return await action(engine)
        finally:
            await engine.dispose()

    return asyncio.run(wrapper())


def _subject() -> str:
    return f"sub-{uuid.uuid4()}"


def test_mandant_wird_mit_audit_angelegt() -> None:
    async def action(engine: AsyncEngine) -> tuple[uuid.UUID, list[str]]:
        tenant = await create_tenant(engine, f"Filiale {uuid.uuid4().hex[:6]}")
        async with engine.connect() as connection:
            rows = await connection.execute(
                text("SELECT action FROM audit_log WHERE tenant_id = :t"), {"t": tenant}
            )
            return tenant, [row[0] for row in rows]

    _tenant, actions = _run(action)
    assert actions == ["mandant.angelegt"]


def test_leerer_mandantenname_wird_abgelehnt() -> None:
    async def action(engine: AsyncEngine) -> None:
        await create_tenant(engine, "   ")

    with pytest.raises(AdminError):
        _run(action)


def test_zuordnung_aendert_rolle_und_protokolliert() -> None:
    subject = _subject()

    async def action(engine: AsyncEngine) -> tuple[str, list[str]]:
        tenant = await create_tenant(engine, "Zuordnung Filiale")
        await assign_member(engine, tenant, subject, "mitarbeiter")
        await assign_member(engine, tenant, subject, "filialleiter")
        async with engine.connect() as connection:
            role = (
                await connection.execute(
                    text(
                        "SELECT m.role FROM memberships m JOIN users u ON u.id = m.user_id "
                        "WHERE m.tenant_id = :t AND u.oidc_subject = :s"
                    ),
                    {"t": tenant, "s": subject},
                )
            ).scalar_one()
            rows = await connection.execute(
                text("SELECT action FROM audit_log WHERE tenant_id = :t ORDER BY id"),
                {"t": tenant},
            )
            return str(role), [row[0] for row in rows]

    role, actions = _run(action)
    assert role == "filialleiter"
    assert actions == ["mandant.angelegt", "mitgliedschaft.gesetzt", "mitgliedschaft.gesetzt"]


def test_unbekannte_rolle_wird_abgelehnt() -> None:
    async def action(engine: AsyncEngine) -> None:
        tenant = await create_tenant(engine, "Rollenfehler")
        await assign_member(engine, tenant, _subject(), "superuser")

    with pytest.raises(AdminError):
        _run(action)


def test_zweiter_mandant_fuer_denselben_benutzer_wird_abgelehnt() -> None:
    subject = _subject()

    async def action(engine: AsyncEngine) -> Any:
        first = await create_tenant(engine, "Erster Mandant")
        second = await create_tenant(engine, "Zweiter Mandant")
        await assign_member(engine, first, subject, "mitarbeiter")
        await assign_member(engine, second, subject, "mitarbeiter")

    with pytest.raises(AdminError, match="bereits einem anderen Mandanten"):
        _run(action)


def test_mandantenliste_laeuft_mit_der_laufzeitrolle(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SENTINEL_DATABASE_URL", str(os.getenv("SENTINEL_TEST_DATABASE_URL")))
    get_settings.cache_clear()

    async def action(engine: AsyncEngine) -> uuid.UUID:
        return await create_tenant(engine, f"Liste {uuid.uuid4().hex[:6]}")

    tenant = _run(action)
    tenants = asyncio.run(run_list_tenants())
    assert tenant in tenants
