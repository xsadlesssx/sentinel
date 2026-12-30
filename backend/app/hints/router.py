"""Prüfansicht für Mitarbeitende: Hinweise lesen, prüfen und den Clip ansehen.

Ein Hinweis wird nie automatisch entschieden. Die Entscheidung trifft ein Mensch über POST /review
(CLAUDE.md Regel 1). Jeder Zugriff auf einen Clip wird im Audit-Log festgehalten.
"""

import json
from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.audit import write_audit
from app.clips_crypto import ClipDecryptionError, associated_data, decrypt
from app.db.tenant import tenant_connection
from app.hints.preview import PreviewError, to_preview_mp4
from app.storage import ClipNotFoundError
from app.tenancy import ActorPruefend

router = APIRouter(prefix="/api/v1/hints", tags=["hinweise"])

_SELECT_HINT = (
    "SELECT h.id, c.name, h.zone_key, h.hint_type, h.occurred_at, h.duration_ms, "
    "CAST(h.overlay AS text), h.status, h.reviewed_at, h.review_note, "
    "(h.clip_key IS NOT NULL) FROM hints h JOIN cameras c ON c.id = h.camera_id"
)


class BoxOut(BaseModel):
    x: float
    y: float
    w: float
    h: float


class HintOut(BaseModel):
    id: UUID
    camera_name: str
    zone_key: str
    hint_type: str
    occurred_at: datetime
    duration_ms: int
    overlay: list[BoxOut]
    status: Literal["offen", "bestaetigt", "verworfen"]
    reviewed_at: datetime | None
    review_note: str | None
    has_clip: bool


class ReviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["bestaetigt", "verworfen"]
    note: str | None = Field(default=None, max_length=500)


def _to_out(row: Any) -> HintOut:
    overlay = json.loads(row[6]) if row[6] else []
    return HintOut(
        id=row[0],
        camera_name=row[1],
        zone_key=row[2],
        hint_type=row[3],
        occurred_at=row[4],
        duration_ms=row[5],
        overlay=[BoxOut(**box) for box in overlay],
        status=row[7],
        reviewed_at=row[8],
        review_note=row[9],
        has_clip=bool(row[10]),
    )


@router.get("", response_model=list[HintOut])
async def list_hints(
    request: Request,
    actor: ActorPruefend,
    status: Annotated[Literal["offen", "bestaetigt", "verworfen", "alle"], Query()] = "offen",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[HintOut]:
    async with tenant_connection(request.app.state.engine, actor.tenant_id) as connection:
        result = await connection.execute(
            text(
                f"{_SELECT_HINT} WHERE (:status = 'alle' OR h.status = :status) "
                "ORDER BY h.occurred_at DESC LIMIT :limit"
            ),
            {"status": status, "limit": limit},
        )
        return [_to_out(row) for row in result.all()]


@router.get("/{hint_id}", response_model=HintOut)
async def get_hint(hint_id: UUID, request: Request, actor: ActorPruefend) -> HintOut:
    async with tenant_connection(request.app.state.engine, actor.tenant_id) as connection:
        result = await connection.execute(text(f"{_SELECT_HINT} WHERE h.id = :id"), {"id": hint_id})
        row = result.first()
    if row is None:
        raise HTTPException(404, "Der Hinweis wurde nicht gefunden.")
    return _to_out(row)


async def _training_allowed(connection: AsyncConnection) -> bool:
    result = await connection.execute(text("SELECT training_allowed FROM tenants"))
    row = result.first()
    return bool(row and row[0])


@router.post("/{hint_id}/review", response_model=HintOut)
async def review_hint(
    hint_id: UUID, body: ReviewIn, request: Request, actor: ActorPruefend
) -> HintOut:
    engine = request.app.state.engine
    async with tenant_connection(engine, actor.tenant_id) as connection:
        locked = await connection.execute(
            text("SELECT status, occurred_at FROM hints WHERE id = :id FOR UPDATE"),
            {"id": hint_id},
        )
        row = locked.first()
        if row is None:
            raise HTTPException(404, "Der Hinweis wurde nicht gefunden.")
        if row[0] != "offen":
            raise HTTPException(409, "Der Hinweis wurde bereits geprüft.")
        await connection.execute(
            text(
                "UPDATE hints SET status = :status, reviewed_by = :user, reviewed_at = now(), "
                "review_note = :note WHERE id = :id"
            ),
            {
                "status": body.decision,
                "user": actor.user_id,
                "note": body.note,
                "id": hint_id,
            },
        )
        await write_audit(
            connection,
            tenant_id=actor.tenant_id,
            actor_user_id=actor.user_id,
            action="hint.reviewed",
            target_type="hint",
            target_id=str(hint_id),
            payload={"entscheidung": body.decision},
        )
        if await _training_allowed(connection):
            await _record_training_sample(connection, hint_id, body.decision)
    return await get_hint(hint_id, request, actor)


async def _record_training_sample(connection: AsyncConnection, hint_id: UUID, label: str) -> None:
    """Stichprobe nur mit Geometrie und Entscheidung. Keine Kennung der Kamera, kein Zeitpunkt."""
    await connection.execute(
        text(
            "INSERT INTO training_samples (tenant_id, hint_id, label, zone_key, hint_type, "
            "duration_ms, overlay) SELECT tenant_id, id, :label, zone_key, hint_type, "
            "duration_ms, overlay FROM hints WHERE id = :id ON CONFLICT (hint_id) DO NOTHING"
        ),
        {"label": label, "id": hint_id},
    )


@router.get("/{hint_id}/clip")
async def get_clip(
    hint_id: UUID,
    request: Request,
    actor: ActorPruefend,
    dateiformat: Literal["ts", "mp4"] = Query("ts", alias="format"),
) -> Response:
    clip_key: bytes | None = request.app.state.clip_key
    store = request.app.state.clip_store
    if clip_key is None or store is None:
        raise HTTPException(503, "Clips sind nicht verfügbar.")
    if dateiformat == "mp4" and not request.app.state.settings.ffmpeg_bin:
        raise HTTPException(503, "Die Vorschau ist nicht eingerichtet.")
    engine = request.app.state.engine
    async with tenant_connection(engine, actor.tenant_id) as connection:
        result = await connection.execute(
            text(
                "SELECT h.clip_key, CAST(h.camera_id AS text), h.occurred_at FROM hints h "
                "WHERE h.id = :id"
            ),
            {"id": hint_id},
        )
        row = result.first()
        if row is None:
            raise HTTPException(404, "Der Hinweis wurde nicht gefunden.")
        if row[0] is None:
            raise HTTPException(404, "Für diesen Hinweis gibt es keinen Clip.")
        occurred_iso = row[2].astimezone(UTC).isoformat()
        # Der Zugriff wird vor dem Lesen protokolliert, auch wenn das Lesen fehlschlägt.
        await write_audit(
            connection,
            tenant_id=actor.tenant_id,
            actor_user_id=actor.user_id,
            action="clip.accessed",
            target_type="hint",
            target_id=str(hint_id),
            payload={"format": dateiformat},
        )
    aad = associated_data(str(hint_id), row[1], occurred_iso)
    try:
        envelope = await store.get(row[0])
    except ClipNotFoundError as exc:
        raise HTTPException(404, "Der Clip ist nicht mehr verfügbar.") from exc
    try:
        plain = decrypt(envelope, clip_key, aad)
    except ClipDecryptionError as exc:
        raise HTTPException(500, "Der Clip kann nicht geprüft werden.") from exc
    if dateiformat == "mp4":
        try:
            preview = await to_preview_mp4(plain, request.app.state.settings.ffmpeg_bin)
        except PreviewError as exc:
            raise HTTPException(422, str(exc)) from exc
        return Response(
            content=preview,
            media_type="video/mp4",
            headers={"Cache-Control": "no-store", "Content-Disposition": "inline"},
        )
    return Response(
        content=plain,
        media_type="video/mp2t",
        headers={"Cache-Control": "no-store", "Content-Disposition": "inline"},
    )
