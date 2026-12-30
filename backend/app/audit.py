"""Audit-Einträge: IDs, Aktion und technische Metadaten, keine Personenmerkmale (Regel 3)."""

import json
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection


async def write_audit(
    connection: AsyncConnection,
    *,
    tenant_id: UUID,
    actor_user_id: UUID | None,
    action: str,
    target_type: str | None,
    target_id: str | None,
    payload: dict[str, Any] | None = None,
) -> None:
    await connection.execute(
        text(
            "INSERT INTO audit_log (tenant_id, actor_user_id, action, target_type, target_id, "
            "payload) VALUES (:tenant, :actor, :action, :target_type, :target_id, "
            "CAST(:payload AS jsonb))"
        ),
        {
            "tenant": tenant_id,
            "actor": actor_user_id,
            "action": action,
            "target_type": target_type,
            "target_id": target_id,
            "payload": json.dumps(payload or {}, sort_keys=True),
        },
    )
