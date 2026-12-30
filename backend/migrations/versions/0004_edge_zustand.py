"""Gemeldeter Zustand je Edge-Gerät (Heartbeat). Der Zeitpunkt des letzten Kontakts liegt schon
in last_seen_at (Migration 0002). Die Spalte speichert nur, ob das Gerät zuletzt Störung meldete.
"""

from collections.abc import Sequence

from alembic import op

revision = "0004_edge_zustand"
down_revision: str | None = "0003_mandanten_liste"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE_STATEMENTS: list[str] = [
    "ALTER TABLE edge_devices ADD COLUMN edge_status text "
    "CHECK (edge_status IN ('laeuft', 'stoerung'))",
]

DOWNGRADE_STATEMENTS: list[str] = [
    "ALTER TABLE edge_devices DROP COLUMN IF EXISTS edge_status",
]


def upgrade() -> None:
    for statement in UPGRADE_STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE_STATEMENTS:
        op.execute(statement)
