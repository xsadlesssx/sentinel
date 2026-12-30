"""Aufbewahrung: löscht Hinweise und Clips, die älter sind als die Frist des Mandanten.

Reihenfolge: Zuerst die Datenbankzeilen löschen und committen, danach die Objekte entfernen.
So bleibt kein Hinweis ohne Clip-Verweis zurück, wenn die Datenbank scheitert.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.audit import write_audit
from app.db.tenant import tenant_connection
from app.storage import ClipStore

log = structlog.get_logger()


@dataclass(frozen=True, slots=True)
class PurgeResult:
    hints_deleted: int
    clips_deleted: int
    clips_failed: int


async def purge_expired(
    engine: AsyncEngine, store: ClipStore | None, tenant_id: UUID, now: datetime
) -> PurgeResult:
    async with tenant_connection(engine, tenant_id) as connection:
        retention = (
            await connection.execute(text("SELECT retention_days FROM tenants"))
        ).scalar_one()
        cutoff = now - timedelta(days=int(retention))
        deleted = (
            await connection.execute(
                text("DELETE FROM hints WHERE occurred_at < :cutoff RETURNING clip_key"),
                {"cutoff": cutoff},
            )
        ).all()
        clip_keys = [row[0] for row in deleted if row[0] is not None]
        await write_audit(
            connection,
            tenant_id=tenant_id,
            actor_user_id=None,
            action="retention.bereinigt",
            target_type="tenant",
            target_id=str(tenant_id),
            payload={
                "hinweise": len(deleted),
                "clips": len(clip_keys),
                "aufbewahrung_tage": int(retention),
            },
        )

    failed = 0
    if store is not None:
        for key in clip_keys:
            try:
                await store.delete(key)
            except Exception:
                failed += 1
    if failed:
        log.error("retention_clip_delete_failed", tenant_id=str(tenant_id), count=failed)
    return PurgeResult(
        hints_deleted=len(deleted),
        clips_deleted=len(clip_keys) - failed,
        clips_failed=failed,
    )
