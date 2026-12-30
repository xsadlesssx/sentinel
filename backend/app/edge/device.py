"""Geräteanmeldung für den Edge-Agenten (ADR-0006).

Der Token kommt im Header `Authorization: Device <token>`. Gespeichert wird nur der SHA-256-Hash.
Die Anmeldung ist unabhängig von Nutzer-JWTs.
"""

import hashlib
import re
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.db.tenant import tenant_connection
from app.edge.ratelimit import RateLimiter

_TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{32,128}$")
_UNAUTHORIZED = {"WWW-Authenticate": "Device"}


@dataclass(frozen=True, slots=True)
class Device:
    tenant_id: UUID
    device_id: UUID
    camera_id: UUID


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _parse_token(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Device "):
        raise HTTPException(401, "Geräteanmeldung fehlt.", headers=_UNAUTHORIZED)
    token = authorization[len("Device ") :].strip()
    if not _TOKEN_PATTERN.match(token):
        raise HTTPException(401, "Geräteanmeldung ungültig.", headers=_UNAUTHORIZED)
    return token


async def device_from_header(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> Device:
    token = _parse_token(authorization)
    engine: AsyncEngine | None = request.app.state.engine
    if engine is None:
        raise HTTPException(503, "Die Datenbank ist nicht verfügbar.")
    async with engine.connect() as connection:
        result = await connection.execute(
            text("SELECT tenant_id, device_id, camera_id FROM resolve_edge_device(:h)"),
            {"h": token_hash(token)},
        )
        row = result.first()
    if row is None:
        raise HTTPException(401, "Geräteanmeldung ungültig.", headers=_UNAUTHORIZED)
    device = Device(tenant_id=row[0], device_id=row[1], camera_id=row[2])
    limiter: RateLimiter = request.app.state.edge_rate_limiter
    if not limiter.allow(str(device.device_id)):
        raise HTTPException(429, "Zu viele Anfragen. Bitte später erneut versuchen.")
    async with tenant_connection(engine, device.tenant_id) as connection:
        await connection.execute(
            text("UPDATE edge_devices SET last_seen_at = now() WHERE id = :id"),
            {"id": device.device_id},
        )
    return device


DeviceDep = Annotated[Device, Depends(device_from_header)]
