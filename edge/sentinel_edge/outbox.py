"""SQLite-Outbox: Ereignisse bleiben lokal, bis die Zentrale sie bestätigt hat (P1).

Fällt die Verbindung aus, bleiben Ereignisse und Clips erhalten. Wiederholungen sind
idempotent, weil die Zentrale die Ereignis-ID als Schlüssel nutzt.
"""

from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_SCHEMA = """
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    payload TEXT NOT NULL,
    clip_path TEXT,
    status TEXT NOT NULL CHECK (status IN ('pending', 'sent')) DEFAULT 'pending',
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt REAL NOT NULL DEFAULT 0,
    last_error TEXT
)
"""

MAX_BACKOFF_SECONDS = 900.0


@dataclass(frozen=True)
class OutboxItem:
    id: int
    event_id: str
    payload: dict[str, Any]
    clip_path: Path | None
    attempts: int


class Outbox:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(path, isolation_level=None)
        self._connection.execute("PRAGMA journal_mode=WAL")
        self._connection.execute(_SCHEMA)

    def close(self) -> None:
        self._connection.close()

    def enqueue(self, event_id: str, payload: dict[str, Any], clip_path: Path | None) -> None:
        """Speichert ein Ereignis. Eine doppelte Ereignis-ID wird ignoriert."""
        self._connection.execute(
            "INSERT OR IGNORE INTO outbox (event_id, payload, clip_path) VALUES (?, ?, ?)",
            (event_id, json.dumps(payload, sort_keys=True), str(clip_path) if clip_path else None),
        )

    def due(self, now: float | None = None, limit: int = 20) -> list[OutboxItem]:
        current = time.time() if now is None else now
        rows = self._connection.execute(
            "SELECT id, event_id, payload, clip_path, attempts FROM outbox "
            "WHERE status = 'pending' AND next_attempt <= ? ORDER BY id LIMIT ?",
            (current, limit),
        ).fetchall()
        return [
            OutboxItem(
                id=row[0],
                event_id=row[1],
                payload=json.loads(row[2]),
                clip_path=Path(row[3]) if row[3] else None,
                attempts=row[4],
            )
            for row in rows
        ]

    def mark_sent(self, item_id: int) -> None:
        self._connection.execute(
            "UPDATE outbox SET status = 'sent', last_error = NULL WHERE id = ?", (item_id,)
        )

    def mark_failed(self, item_id: int, error: str, now: float | None = None) -> float:
        """Setzt den nächsten Versuch mit exponentiellem Abstand. Gibt die Wartezeit zurück."""
        current = time.time() if now is None else now
        row = self._connection.execute(
            "SELECT attempts FROM outbox WHERE id = ?", (item_id,)
        ).fetchone()
        attempts = (row[0] if row else 0) + 1
        delay = min(MAX_BACKOFF_SECONDS, 2.0 ** min(attempts, 12))
        self._connection.execute(
            "UPDATE outbox SET attempts = ?, next_attempt = ?, last_error = ? WHERE id = ?",
            (attempts, current + delay, error[:200], item_id),
        )
        return delay

    def pending_count(self) -> int:
        row = self._connection.execute("SELECT COUNT(*) FROM outbox WHERE status = 'pending'")
        return int(row.fetchone()[0])

    def sent_count(self) -> int:
        row = self._connection.execute("SELECT COUNT(*) FROM outbox WHERE status = 'sent'")
        return int(row.fetchone()[0])

    def entries(self) -> list[tuple[str, str, Path | None]]:
        """Alle Einträge als (Ereignis-ID, Status, Clip-Pfad). Für Betrieb und Prüfung."""
        rows = self._connection.execute(
            "SELECT event_id, status, clip_path FROM outbox ORDER BY id"
        ).fetchall()
        return [(row[0], row[1], Path(row[2]) if row[2] else None) for row in rows]

    def payload_of(self, event_id: str) -> dict[str, Any] | None:
        row = self._connection.execute(
            "SELECT payload FROM outbox WHERE event_id = ?", (event_id,)
        ).fetchone()
        return json.loads(row[0]) if row else None

    def last_error(self, event_id: str) -> str | None:
        row = self._connection.execute(
            "SELECT last_error FROM outbox WHERE event_id = ?", (event_id,)
        ).fetchone()
        return row[0] if row else None
