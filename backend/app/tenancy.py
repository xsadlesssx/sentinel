"""Mandantenzuordnung und Rollenprüfung für Nutzer (ADR-0003).

Ein Nutzer gehört genau einem Mandanten. Die Rolle aus der Datenbank muss zur Rolle im Token
passen (Zwei-Schlüssel-Prinzip). Fehlt eines davon, gibt es keinen Zugriff.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

import structlog
from fastapi import Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.audit import write_audit
from app.auth.dependencies import CurrentUser
from app.auth.models import AuthenticatedUser
from app.db.tenant import tenant_connection

log = structlog.get_logger()


@dataclass(frozen=True, slots=True)
class Actor:
    """Die handelnde Person im Mandanten. Nur IDs, keine E-Mail und kein Name."""

    subject: str
    tenant_id: UUID
    user_id: UUID
    role: str


async def resolve_memberships(engine: AsyncEngine, subject: str) -> list[tuple[UUID, UUID, str]]:
    """Mandanten eines Nutzers über die Funktion resolve_membership (SECURITY DEFINER)."""
    async with engine.connect() as connection:
        result = await connection.execute(
            text("SELECT tenant_id, user_id, role FROM resolve_membership(:subject)"),
            {"subject": subject},
        )
        return [(row[0], row[1], row[2]) for row in result.all()]


async def _record_denied(
    engine: AsyncEngine, tenant_id: UUID, user_id: UUID, role: str, allowed: frozenset[str]
) -> None:
    """Protokolliert eine Ablehnung im Audit-Log. Nur IDs und Rollen, keine Personendaten."""
    async with tenant_connection(engine, tenant_id) as connection:
        await write_audit(
            connection,
            tenant_id=tenant_id,
            actor_user_id=user_id,
            action="zugriff.abgelehnt",
            target_type=None,
            target_id=None,
            payload={"rolle": role, "erforderlich": sorted(allowed)},
        )
    log.warning("zugriff_abgelehnt", tenant_id=str(tenant_id), user_id=str(user_id), rolle=role)


def actor_with_roles(
    allowed: frozenset[str],
) -> Callable[[Request, AuthenticatedUser], Awaitable[Actor]]:
    async def dependency(request: Request, user: CurrentUser) -> Actor:
        engine: AsyncEngine | None = request.app.state.engine
        if engine is None:
            raise HTTPException(status_code=503, detail="Die Datenbank ist nicht verfügbar.")
        memberships = await resolve_memberships(engine, user.subject)
        if len(memberships) != 1:
            log.warning("zugriff_ohne_eindeutigen_mandanten", anzahl=len(memberships))
            raise HTTPException(
                status_code=403, detail="Der Zugriff ist keinem Mandanten eindeutig zugeordnet."
            )
        tenant_id, user_id, role = memberships[0]
        if role not in allowed or role not in user.roles:
            await _record_denied(engine, tenant_id, user_id, role, allowed)
            raise HTTPException(
                status_code=403, detail="Diese Aktion ist für Ihre Rolle nicht erlaubt."
            )
        return Actor(subject=user.subject, tenant_id=tenant_id, user_id=user_id, role=role)

    return dependency


PRUEFENDE = frozenset({"mitarbeiter", "filialleiter", "admin", "owner"})
EINSTELLUNGEN_LESEN = frozenset({"admin", "owner", "auditor"})
EINSTELLUNGEN_AENDERN = frozenset({"admin", "owner"})
EXPORT = frozenset({"auditor", "admin", "owner"})
ALLE_ROLLEN = frozenset({"owner", "admin", "filialleiter", "mitarbeiter", "auditor"})

ActorPruefend = Annotated[Actor, Depends(actor_with_roles(PRUEFENDE))]
