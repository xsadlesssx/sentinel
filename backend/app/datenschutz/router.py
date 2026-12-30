"""Datenschutz-Center: Aufbewahrung, Trainingsnutzung und Audit-Export (P4, P5)."""

import csv
import io
import json
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from app.audit import write_audit
from app.db.tenant import tenant_connection
from app.tenancy import (
    EINSTELLUNGEN_AENDERN,
    EINSTELLUNGEN_LESEN,
    EXPORT,
    Actor,
    actor_with_roles,
)

router = APIRouter(prefix="/api/v1", tags=["datenschutz"])

ActorLesen = Annotated[Actor, Depends(actor_with_roles(EINSTELLUNGEN_LESEN))]
ActorAendern = Annotated[Actor, Depends(actor_with_roles(EINSTELLUNGEN_AENDERN))]
ActorExport = Annotated[Actor, Depends(actor_with_roles(EXPORT))]

MAX_EXPORT_ROWS = 10_000
_CSV_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


class Einstellungen(BaseModel):
    model_config = ConfigDict(extra="forbid")

    retention_days: int = Field(ge=1, le=365)
    training_allowed: bool


async def _read_settings(connection: Any) -> Einstellungen:
    result = await connection.execute(text("SELECT retention_days, training_allowed FROM tenants"))
    row = result.first()
    if row is None:
        raise RuntimeError("Mandant nicht gefunden")
    return Einstellungen(retention_days=row[0], training_allowed=row[1])


@router.get("/datenschutz/einstellungen", response_model=Einstellungen)
async def read_settings(request: Request, actor: ActorLesen) -> Einstellungen:
    async with tenant_connection(request.app.state.engine, actor.tenant_id) as connection:
        return await _read_settings(connection)


@router.put("/datenschutz/einstellungen", response_model=Einstellungen)
async def update_settings(
    body: Einstellungen, request: Request, actor: ActorAendern
) -> Einstellungen:
    async with tenant_connection(request.app.state.engine, actor.tenant_id) as connection:
        before = await _read_settings(connection)
        await connection.execute(
            text(
                "UPDATE tenants SET retention_days = :days, training_allowed = :training "
                "WHERE id = :tenant"
            ),
            {
                "days": body.retention_days,
                "training": body.training_allowed,
                "tenant": actor.tenant_id,
            },
        )
        changed = {
            name: {"vorher": getattr(before, name), "nachher": getattr(body, name)}
            for name in ("retention_days", "training_allowed")
            if getattr(before, name) != getattr(body, name)
        }
        if changed:
            await write_audit(
                connection,
                tenant_id=actor.tenant_id,
                actor_user_id=actor.user_id,
                action="datenschutz.geaendert",
                target_type="tenant",
                target_id=str(actor.tenant_id),
                payload={"aenderungen": changed},
            )
    return body


def _csv_safe(value: Any) -> str:
    """Schützt vor Formelinjektion in Tabellenkalkulationen."""
    text_value = "" if value is None else str(value)
    if text_value.startswith(_CSV_FORMULA_START):
        return "'" + text_value
    return text_value


@router.get("/audit/export")
async def export_audit(
    request: Request,
    actor: ActorExport,
    limit: Annotated[int, Query(ge=1, le=MAX_EXPORT_ROWS)] = 5000,
) -> Response:
    async with tenant_connection(request.app.state.engine, actor.tenant_id) as connection:
        result = await connection.execute(
            text(
                "SELECT id, occurred_at, action, actor_user_id, target_type, target_id, "
                "CAST(payload AS text) FROM audit_log ORDER BY id LIMIT :limit"
            ),
            {"limit": limit},
        )
        rows = result.all()
        await write_audit(
            connection,
            tenant_id=actor.tenant_id,
            actor_user_id=actor.user_id,
            action="audit.exportiert",
            target_type="tenant",
            target_id=str(actor.tenant_id),
            payload={"zeilen": len(rows)},
        )
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["id", "zeitpunkt", "aktion", "akteur", "ziel_typ", "ziel_id", "details"])
    for row in rows:
        occurred = row[1].astimezone(UTC).isoformat()
        details = json.dumps(json.loads(row[6]), ensure_ascii=False, sort_keys=True)
        writer.writerow(
            [
                _csv_safe(row[0]),
                _csv_safe(occurred),
                _csv_safe(row[2]),
                _csv_safe(row[3]),
                _csv_safe(row[4]),
                _csv_safe(row[5]),
                _csv_safe(details),
            ]
        )
    filename = f"audit-{datetime.now(UTC):%Y%m%d-%H%M%S}.csv"
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )
