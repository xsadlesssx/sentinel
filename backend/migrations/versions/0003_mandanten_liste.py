"""Mandantenliste für den Aufbewahrungslauf ohne Besitzer-Verbindung.

Eine Funktion mit SECURITY DEFINER liefert nur die Mandanten-IDs. Die Laufzeit-Rolle darf sie
aufrufen. Damit braucht der geplante Lauf keine Besitzer-Verbindung mehr (siehe docs/betrieb.md).
"""

from collections.abc import Sequence

from alembic import op

revision = "0003_mandanten_liste"
down_revision: str | None = "0002_edge_hinweise"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE_STATEMENTS: list[str] = [
    """
    CREATE FUNCTION tenant_ids_for_retention()
    RETURNS SETOF uuid
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = public, pg_temp
    SET row_security = off
    AS $$
        SELECT id FROM tenants ORDER BY created_at
    $$
    """,
    "REVOKE ALL ON FUNCTION tenant_ids_for_retention() FROM PUBLIC",
    "GRANT EXECUTE ON FUNCTION tenant_ids_for_retention() TO sentinel_app",
]

DOWNGRADE_STATEMENTS: list[str] = [
    "DROP FUNCTION IF EXISTS tenant_ids_for_retention()",
]


def upgrade() -> None:
    for statement in UPGRADE_STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE_STATEMENTS:
        op.execute(statement)
