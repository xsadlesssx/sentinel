"""Baut die Ereignis-Nutzlast für die Zentrale.

Die Nutzlast enthält nur technische Angaben: Kamera, Zone, Zeit, Dauer, Hinweistyp, Box-Geometrie.
Keine Personenmerkmale (CLAUDE.md Regel 3, ADR-0004, ADR-0005).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sentinel_edge.motion import MotionEvent

HINT_TYPE = "auffaellige_bewegung"


@dataclass(frozen=True)
class EdgeEvent:
    event_id: str
    camera_id: str
    zone_key: str
    occurred_at: datetime
    duration_ms: int
    boxes: list[dict[str, float]]

    def payload(self) -> dict[str, Any]:
        return {
            "id": self.event_id,
            "camera_id": self.camera_id,
            "zone_key": self.zone_key,
            "hint_type": HINT_TYPE,
            "occurred_at": self.occurred_at.isoformat(),
            "duration_ms": self.duration_ms,
            "overlay": self.boxes,
        }


def to_edge_event(event: MotionEvent, camera_id: str, stream_started_at: datetime) -> EdgeEvent:
    """Rechnet Stream-Sekunden in UTC-Zeit um und erzeugt eine eindeutige Ereignis-ID."""
    if stream_started_at.tzinfo is None:
        raise ValueError("stream_started_at braucht eine Zeitzone")
    occurred = stream_started_at.astimezone(UTC) + timedelta(seconds=event.start)
    duration_ms = max(0, round((event.end - event.start) * 1000))
    return EdgeEvent(
        event_id=str(uuid.uuid4()),
        camera_id=camera_id,
        zone_key=event.zone_key,
        occurred_at=occurred,
        duration_ms=duration_ms,
        boxes=[box.as_dict() for box in event.boxes],
    )
