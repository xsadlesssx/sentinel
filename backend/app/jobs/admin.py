"""Einrichtung von Mandanten und Zuordnung von Benutzern (Besitzer-Verbindung).

Die Befehle laufen mit SENTINEL_MIGRATION_DATABASE_URL. Die Laufzeit-Rolle darf durch RLS
keinen Mandanten anlegen. Jede Änderung schreibt einen Audit-Eintrag ohne Personendaten.
Benutzer werden nur über die pseudonyme OIDC-Subject-ID angelegt (siehe Migration 0001).
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.audit import write_audit
from app.config import get_settings
from app.db.engine import create_engine

ROLLEN = ("owner", "admin", "filialleiter", "mitarbeiter", "auditor")


class AdminError(ValueError):
    """Eingabe oder Zustand verbietet die Änderung. Die Meldung ist für Menschen bestimmt."""


async def create_tenant(engine: AsyncEngine, name: str) -> UUID:
    cleaned = name.strip()
    if not 1 <= len(cleaned) <= 200:
        raise AdminError("Der Name muss 1 bis 200 Zeichen lang sein.")
    async with engine.begin() as connection:
        result = await connection.execute(
            text("INSERT INTO tenants (name) VALUES (:n) RETURNING id"), {"n": cleaned}
        )
        tenant_id: UUID = result.scalar_one()
        await write_audit(
            connection,
            tenant_id=tenant_id,
            actor_user_id=None,
            action="mandant.angelegt",
            target_type="tenant",
            target_id=str(tenant_id),
        )
    return tenant_id


async def assign_member(engine: AsyncEngine, tenant_id: UUID, subject: str, role: str) -> UUID:
    if role not in ROLLEN:
        raise AdminError(f"Unbekannte Rolle. Erlaubt sind: {', '.join(ROLLEN)}.")
    cleaned = subject.strip()
    if not 1 <= len(cleaned) <= 255:
        raise AdminError("Die Subject-ID muss 1 bis 255 Zeichen lang sein.")
    async with engine.begin() as connection:
        tenant = await connection.execute(
            text("SELECT 1 FROM tenants WHERE id = :t"), {"t": tenant_id}
        )
        if tenant.first() is None:
            raise AdminError("Der Mandant existiert nicht.")
        result = await connection.execute(
            text(
                "INSERT INTO users (oidc_subject) VALUES (:s) "
                "ON CONFLICT (oidc_subject) DO UPDATE SET oidc_subject = EXCLUDED.oidc_subject "
                "RETURNING id"
            ),
            {"s": cleaned},
        )
        user_id: UUID = result.scalar_one()
        other = await connection.execute(
            text("SELECT 1 FROM memberships WHERE user_id = :u AND tenant_id <> :t LIMIT 1"),
            {"u": user_id, "t": tenant_id},
        )
        if other.first() is not None:
            raise AdminError(
                "Der Benutzer ist bereits einem anderen Mandanten zugeordnet. "
                "Ein Benutzer hat genau eine Zuordnung (app/tenancy.py)."
            )
        await connection.execute(
            text(
                "INSERT INTO memberships (tenant_id, user_id, role) VALUES (:t, :u, :r) "
                "ON CONFLICT (tenant_id, user_id) DO UPDATE SET role = EXCLUDED.role"
            ),
            {"t": tenant_id, "u": user_id, "r": role},
        )
        await write_audit(
            connection,
            tenant_id=tenant_id,
            actor_user_id=None,
            action="mitgliedschaft.gesetzt",
            target_type="user",
            target_id=str(user_id),
            payload={"rolle": role},
        )
    return user_id


def owner_url() -> str:
    url = get_settings().migration_database_url
    if not url:
        raise AdminError("SENTINEL_MIGRATION_DATABASE_URL ist nicht gesetzt.")
    return url


async def run_create_tenant(name: str) -> UUID:
    engine = create_engine(owner_url())
    try:
        return await create_tenant(engine, name)
    finally:
        await engine.dispose()


async def run_assign_member(tenant_id: UUID, subject: str, role: str) -> UUID:
    engine = create_engine(owner_url())
    try:
        return await assign_member(engine, tenant_id, subject, role)
    finally:
        await engine.dispose()


async def run_list_tenants() -> list[UUID]:
    """Alle Mandanten-IDs über die Funktion tenant_ids_for_retention (Migration 0003).

    Läuft mit der Laufzeit-Rolle. Die Besitzer-Verbindung wird dafür nicht gebraucht.
    """
    settings = get_settings()
    if settings.database_url is None:
        raise AdminError("SENTINEL_DATABASE_URL ist nicht gesetzt.")
    engine = create_engine(settings.database_url)
    try:
        async with engine.connect() as connection:
            rows = await connection.execute(text("SELECT tenant_ids_for_retention()"))
            return [row[0] for row in rows]
    finally:
        await engine.dispose()
