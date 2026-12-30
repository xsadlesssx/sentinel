"""Mandantenkontext für Datenbank-Transaktionen (ADR-0003).

Jede Transaktion, die mandantenbezogene Daten liest oder schreibt, muss über
`tenant_connection` laufen. Ohne gesetzten Mandanten liefert RLS keine Zeilen
(fail closed).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

TENANT_SETTING = "app.tenant_id"


async def bind_tenant(connection: AsyncConnection, tenant_id: UUID) -> None:
    """Setzt den Mandanten für die laufende Transaktion (Wirkung wie SET LOCAL)."""
    await connection.execute(
        text("SELECT set_config(:name, :value, true)"),
        {"name": TENANT_SETTING, "value": str(tenant_id)},
    )


@asynccontextmanager
async def tenant_connection(engine: AsyncEngine, tenant_id: UUID) -> AsyncIterator[AsyncConnection]:
    """Öffnet eine Transaktion, die an genau einen Mandanten gebunden ist."""
    async with engine.begin() as connection:
        await bind_tenant(connection, tenant_id)
        yield connection
