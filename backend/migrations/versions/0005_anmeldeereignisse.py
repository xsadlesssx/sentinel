"""Zeiger für die Abholung der Keycloak-Anmeldeereignisse.

Die Tabelle gehört keinem Mandanten und hat keine Personendaten. Sie enthält nur den Zeitpunkt
des letzten übernommenen Ereignisses und die gekürzten Prüfsummen der Ereignisse zu genau
diesem Zeitpunkt.
"""

from collections.abc import Sequence

from alembic import op

revision = "0005_anmeldeereignisse"
down_revision: str | None = "0004_edge_zustand"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE_STATEMENTS: list[str] = [
    """
    CREATE TABLE keycloak_ereignis_zeiger (
        id integer PRIMARY KEY CHECK (id = 1),
        zeitpunkt_ms bigint NOT NULL DEFAULT 0 CHECK (zeitpunkt_ms >= 0),
        pruefsummen text[] NOT NULL DEFAULT '{}'
    )
    """,
    "INSERT INTO keycloak_ereignis_zeiger (id) VALUES (1)",
    "GRANT SELECT, UPDATE ON keycloak_ereignis_zeiger TO sentinel_app",
]

DOWNGRADE_STATEMENTS: list[str] = [
    "DROP TABLE IF EXISTS keycloak_ereignis_zeiger",
]


def upgrade() -> None:
    for statement in UPGRADE_STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE_STATEMENTS:
        op.execute(statement)
