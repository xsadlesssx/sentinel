"""Ingest-Routen für Edge-Geräte (ADR-0006). Jede Route prüft das Gerät, nie einen Nutzer-JWT."""

import hashlib
import json
import re
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy import text

from app.clips_crypto import is_envelope
from app.db.tenant import tenant_connection
from app.edge.device import DeviceDep
from app.storage import ClipStore

router = APIRouter(prefix="/api/v1/edge", tags=["edge"])

_SHA256 = re.compile(r"^[0-9a-f]{64}$")


class BoxIn(BaseModel):
    # extra="forbid": Unbekannte Felder werden abgelehnt. So kommen keine Personenmerkmale an
    # (CLAUDE.md Regel 3, ADR-0004, ADR-0005).
    model_config = ConfigDict(extra="forbid")

    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    w: float = Field(gt=0, le=1)
    h: float = Field(gt=0, le=1)


class EventIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    camera_id: UUID
    zone_key: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    hint_type: Literal["auffaellige_bewegung"]
    occurred_at: AwareDatetime
    duration_ms: int = Field(ge=0, le=3_600_000)
    overlay: list[BoxIn] = Field(default_factory=list, max_length=50)


class EventReceipt(BaseModel):
    id: UUID
    status: Literal["offen"]


@router.post("/events", status_code=201, response_model=EventReceipt)
async def ingest_event(
    body: EventIn, request: Request, response: Response, device: DeviceDep
) -> EventReceipt:
    if body.camera_id != device.camera_id:
        raise HTTPException(403, "Die Kamera gehört nicht zu diesem Gerät.")
    engine = request.app.state.engine
    async with tenant_connection(engine, device.tenant_id) as connection:
        inserted = await connection.execute(
            text(
                "INSERT INTO hints (id, tenant_id, camera_id, device_id, zone_key, hint_type, "
                "occurred_at, duration_ms, overlay) VALUES (:id, :tenant, :camera, :device, "
                ":zone, :hint_type, :occurred_at, :duration, CAST(:overlay AS jsonb)) "
                "ON CONFLICT (id) DO NOTHING RETURNING id"
            ),
            {
                "id": body.id,
                "tenant": device.tenant_id,
                "camera": device.camera_id,
                "device": device.device_id,
                "zone": body.zone_key,
                "hint_type": body.hint_type,
                "occurred_at": body.occurred_at,
                "duration": body.duration_ms,
                "overlay": json.dumps([box.model_dump() for box in body.overlay]),
            },
        )
        created = inserted.first() is not None
        if not created:
            # Wiederholung desselben Geräts ist idempotent. Fremde IDs bleiben unsichtbar (RLS).
            existing = await connection.execute(
                text("SELECT device_id FROM hints WHERE id = :id"), {"id": body.id}
            )
            row = existing.first()
            if row is None or row[0] != device.device_id:
                raise HTTPException(409, "Die Ereignis-ID ist bereits vergeben.")
            response.status_code = 200
    if created:
        await request.app.state.notifier.hint_created(device.tenant_id, body.id)
    return EventReceipt(id=body.id, status="offen")


async def _read_limited(request: Request, max_bytes: int) -> bytes:
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > max_bytes:
        raise HTTPException(413, "Der Clip ist zu groß.")
    chunks: list[bytes] = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(413, "Der Clip ist zu groß.")
        chunks.append(chunk)
    return b"".join(chunks)


@router.put("/events/{event_id}/clip", status_code=204)
async def upload_clip(
    event_id: UUID,
    request: Request,
    device: DeviceDep,
    x_clip_sha256: Annotated[str | None, Header(alias="X-Clip-SHA256")] = None,
) -> Response:
    store: ClipStore | None = request.app.state.clip_store
    if store is None:
        raise HTTPException(503, "Der Objektspeicher ist nicht verfügbar.")
    if x_clip_sha256 is None or not _SHA256.match(x_clip_sha256):
        raise HTTPException(422, "Die Prüfsumme fehlt oder ist ungültig.")
    limit: int = request.app.state.settings.edge_clip_max_bytes
    data = await _read_limited(request, limit)
    if hashlib.sha256(data).hexdigest() != x_clip_sha256:
        raise HTTPException(422, "Die Prüfsumme stimmt nicht.")
    if not is_envelope(data):
        raise HTTPException(422, "Das Format des Clips ist ungültig.")

    engine = request.app.state.engine
    async with tenant_connection(engine, device.tenant_id) as connection:
        result = await connection.execute(
            text("SELECT clip_sha256 FROM hints WHERE id = :id AND device_id = :device"),
            {"id": event_id, "device": device.device_id},
        )
        row = result.first()
    if row is None:
        raise HTTPException(404, "Das Ereignis ist nicht bekannt.")
    if row[0] is not None:
        if row[0] == x_clip_sha256:
            return Response(status_code=204)
        raise HTTPException(409, "Für dieses Ereignis liegt bereits ein anderer Clip vor.")

    key = f"{device.tenant_id}/{event_id}.snt"
    await store.put(key, data)
    async with tenant_connection(engine, device.tenant_id) as connection:
        await connection.execute(
            text(
                "UPDATE hints SET clip_key = :key, clip_sha256 = :sha, clip_bytes = :size "
                "WHERE id = :id AND device_id = :device AND clip_sha256 IS NULL"
            ),
            {
                "key": key,
                "sha": x_clip_sha256,
                "size": len(data),
                "id": event_id,
                "device": device.device_id,
            },
        )
    return Response(status_code=204)


class HeartbeatIn(BaseModel):
    # Das Gerät meldet nur, ob es läuft. Weitere Angaben gibt es nicht (extra="forbid").
    model_config = ConfigDict(extra="forbid")

    status: Literal["laeuft", "stoerung"]


@router.post("/heartbeat", status_code=204)
async def heartbeat(body: HeartbeatIn, request: Request, device: DeviceDep) -> Response:
    """Meldet den Zustand des Geräts. Der Kontaktzeitpunkt setzt die Geräteanmeldung selbst."""
    engine = request.app.state.engine
    async with tenant_connection(engine, device.tenant_id) as connection:
        await connection.execute(
            text("UPDATE edge_devices SET edge_status = :s WHERE id = :id"),
            {"s": body.status, "id": device.device_id},
        )
    return Response(status_code=204)
