"""Integrationstests für Row-Level-Security (ADR-0003).

Voraussetzungen:
- Migrationen sind angewendet (`uv run alembic upgrade head`).
- SENTINEL_TEST_DATABASE_URL: Laufzeit-Rolle sentinel_app_login (kein Owner, kein BYPASSRLS).
- SENTINEL_TEST_OWNER_URL: Owner-Rolle, nur zum Anlegen der Testdaten.
"""

import asyncio
import os
import uuid
from collections.abc import Coroutine
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.db.tenant import tenant_connection

APP_URL = os.getenv("SENTINEL_TEST_DATABASE_URL")
OWNER_URL = os.getenv("SENTINEL_TEST_OWNER_URL")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not (APP_URL and OWNER_URL),
        reason="SENTINEL_TEST_DATABASE_URL und SENTINEL_TEST_OWNER_URL sind nicht gesetzt",
    ),
]


def run[T](coroutine: Coroutine[Any, Any, T]) -> T:
    return asyncio.run(coroutine)


def _app_engine() -> AsyncEngine:
    assert APP_URL is not None
    return create_async_engine(APP_URL)


def _owner_engine() -> AsyncEngine:
    assert OWNER_URL is not None
    return create_async_engine(OWNER_URL)


async def _seed() -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    """Legt zwei Mandanten an. Gibt A, B und einen Nutzer ohne Mitgliedschaft zurück."""
    tenant_a, tenant_b, stranger = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    user = uuid.uuid4()
    engine = _owner_engine()
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text("INSERT INTO tenants (id, name) VALUES (:a, 'Mandant A'), (:b, 'Mandant B')"),
                {"a": tenant_a, "b": tenant_b},
            )
            await connection.execute(
                text("INSERT INTO users (id, oidc_subject) VALUES (:u, :su), (:s, :ss)"),
                {"u": user, "su": f"test-{user}", "s": stranger, "ss": f"test-{stranger}"},
            )
            await connection.execute(
                text(
                    "INSERT INTO memberships (tenant_id, user_id, role) VALUES "
                    "(:a, :u, 'admin'), (:b, :u, 'auditor')"
                ),
                {"a": tenant_a, "b": tenant_b, "u": user},
            )
    finally:
        await engine.dispose()
    return tenant_a, tenant_b, stranger


async def _visible_tenants(tenant_id: uuid.UUID) -> set[str]:
    engine = _app_engine()
    try:
        async with tenant_connection(engine, tenant_id) as connection:
            rows = (await connection.execute(text("SELECT id FROM tenants"))).scalars().all()
        return {str(row) for row in rows}
    finally:
        await engine.dispose()


async def _visible_without_binding() -> list[Any]:
    engine = _app_engine()
    try:
        async with engine.begin() as connection:
            return list((await connection.execute(text("SELECT id FROM tenants"))).all())
    finally:
        await engine.dispose()


async def _insert_foreign_membership(
    tenant_id: uuid.UUID, foreign_tenant_id: uuid.UUID, user_id: uuid.UUID
) -> None:
    engine = _app_engine()
    try:
        async with tenant_connection(engine, tenant_id) as connection:
            await connection.execute(
                text(
                    "INSERT INTO memberships (tenant_id, user_id, role) VALUES (:t, :u, 'auditor')"
                ),
                {"t": foreign_tenant_id, "u": user_id},
            )
    finally:
        await engine.dispose()


async def _owner_update_audit(tenant_id: uuid.UUID) -> None:
    engine = _owner_engine()
    try:
        async with tenant_connection(engine, tenant_id) as connection:
            await connection.execute(
                text("INSERT INTO audit_log (tenant_id, action) VALUES (:t, 'test.seed')"),
                {"t": tenant_id},
            )
        async with tenant_connection(engine, tenant_id) as connection:
            await connection.execute(text("UPDATE audit_log SET action = 'manipuliert'"))
    finally:
        await engine.dispose()


def test_app_sees_only_the_bound_tenant() -> None:
    tenant_a, tenant_b, _ = run(_seed())

    assert run(_visible_tenants(tenant_a)) == {str(tenant_a)}
    assert run(_visible_tenants(tenant_b)) == {str(tenant_b)}


def test_without_bound_tenant_no_rows_are_visible() -> None:
    run(_seed())

    assert run(_visible_without_binding()) == []


def test_tenant_cannot_write_membership_into_another_tenant() -> None:
    tenant_a, tenant_b, stranger = run(_seed())

    with pytest.raises(DBAPIError):
        run(_insert_foreign_membership(tenant_a, tenant_b, stranger))


def test_audit_log_cannot_be_changed_even_by_owner() -> None:
    tenant_a, _, _ = run(_seed())

    with pytest.raises(DBAPIError):
        run(_owner_update_audit(tenant_a))
