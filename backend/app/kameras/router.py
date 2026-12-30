"""Statusliste der Kameras für Mitarbeitende und Filialleitung (Kamera-Ausfall-Meldung).

Lesen darf, wer Hinweise prüfen darf. Der Auditor sieht keine Betriebszustände von Kameras.
"""

from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict
from sqlalchemy import text

from app.db.tenant import tenant_connection
from app.kameras.zustand import ermittle_zustand
from app.tenancy import ActorPruefend

router = APIRouter(prefix="/api/v1/kameras", tags=["kameras"])


class KameraStatusOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    kamera: str
    geraet: str
    zustand: Literal["verbunden", "stoerung", "keine_verbindung", "nie_verbunden"]
    letzter_kontakt: AwareDatetime | None


@router.get("/status", response_model=list[KameraStatusOut])
async def kamera_status(request: Request, actor: ActorPruefend) -> list[KameraStatusOut]:
    engine = request.app.state.engine
    offline = timedelta(seconds=request.app.state.settings.edge_offline_after_seconds)
    now = datetime.now(UTC)
    async with tenant_connection(engine, actor.tenant_id) as connection:
        result = await connection.execute(
            text(
                "SELECT c.name, d.name, d.last_seen_at, d.edge_status "
                "FROM edge_devices d JOIN cameras c ON c.id = d.camera_id "
                "WHERE d.revoked_at IS NULL ORDER BY c.name, d.name"
            )
        )
        rows = result.all()
    return [
        KameraStatusOut(
            kamera=row[0],
            geraet=row[1],
            zustand=ermittle_zustand(row[2], row[3], now, offline),
            letzter_kontakt=row[2],
        )
        for row in rows
    ]
