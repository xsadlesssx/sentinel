"""Benachrichtigung über neue Hinweise.

Die Telefon-Benachrichtigung (ADR-0004) braucht einen Anbieter, eine Einwilligung und eine DSFA.
Bis dahin schreibt der Standardadapter nur IDs in das Log.
"""

from typing import Protocol
from uuid import UUID

import structlog

log = structlog.get_logger()


class HintNotifier(Protocol):
    async def hint_created(self, tenant_id: UUID, hint_id: UUID) -> None: ...


class LogNotifier:
    async def hint_created(self, tenant_id: UUID, hint_id: UUID) -> None:
        log.info("hint_created", tenant_id=str(tenant_id), hint_id=str(hint_id))
