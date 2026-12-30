import asyncio
from typing import Any
from uuid import UUID

from app.db.tenant import TENANT_SETTING, bind_tenant


class _RecordingConnection:
    """Ersetzt AsyncConnection und merkt sich die ausgeführten Statements."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def execute(self, statement: Any, parameters: dict[str, Any]) -> None:
        self.calls.append((str(statement), parameters))


def test_bind_tenant_sets_transaction_local_setting() -> None:
    tenant_id = UUID("11111111-2222-3333-4444-555555555555")
    connection = _RecordingConnection()

    asyncio.run(bind_tenant(connection, tenant_id))  # type: ignore[arg-type]

    assert len(connection.calls) == 1
    statement, parameters = connection.calls[0]
    assert "set_config" in statement
    assert "true" in statement  # true = nur für die laufende Transaktion (SET LOCAL)
    assert parameters == {"name": TENANT_SETTING, "value": str(tenant_id)}
