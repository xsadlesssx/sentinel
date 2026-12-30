"""Abgleich des Objektspeichers mit der Datenbank: verwaiste und fehlende Clips finden.

Verwaist ist ein Objekt, auf das kein Hinweis zeigt und das älter ist als die Schonfrist.
Die Schonfrist deckt den Abstand zwischen Upload und Eintrag des Schlüssels am Hinweis ab: Der
Edge lädt den Clip hoch und setzt danach den Schlüssel. Fehlend ist ein Schlüssel am Hinweis,
dessen Objekt im Speicher fehlt, wenn der Hinweis älter als die Schonfrist ist.

Reihenfolge beim Lauf: erst den Speicher listen, dann die Verweise lesen. Ein Upload, der
zwischen beiden Schritten fertig wird, ist dann entweder gelistet oder als Verweis sichtbar,
und die Schonfrist fängt den Rest ab. Gelöscht wird nur, wenn der Aufrufer es verlangt.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.audit import write_audit
from app.db.tenant import tenant_connection
from app.storage import ClipStore, StoredObject

log = structlog.get_logger()


@dataclass(frozen=True, slots=True)
class Verweis:
    key: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class Abgleich:
    objekte: int
    referenziert: int
    verwaist: tuple[str, ...]
    frisch: int
    fehlend: tuple[str, ...]


def abgleichen(
    objekte: Sequence[StoredObject],
    verweise: Sequence[Verweis],
    now: datetime,
    schonfrist: timedelta,
) -> Abgleich:
    """Reine Auswertung ohne Datenbank und Speicher. Dadurch leicht zu prüfen."""
    im_speicher = {objekt.key for objekt in objekte}
    referenzen = {verweis.key for verweis in verweise}
    verwaist = sorted(
        objekt.key
        for objekt in objekte
        if objekt.key not in referenzen and now - objekt.modified >= schonfrist
    )
    frisch = sum(
        1
        for objekt in objekte
        if objekt.key not in referenzen and now - objekt.modified < schonfrist
    )
    fehlend = sorted(
        {
            verweis.key
            for verweis in verweise
            if verweis.key not in im_speicher and now - verweis.created_at >= schonfrist
        }
    )
    return Abgleich(
        objekte=len(objekte),
        referenziert=len(referenzen & im_speicher),
        verwaist=tuple(verwaist),
        frisch=frisch,
        fehlend=tuple(fehlend),
    )


async def lade_verweise(engine: AsyncEngine, tenants: Sequence[UUID]) -> list[Verweis]:
    """Alle Clip-Schlüssel der Hinweise, mandantenweise über die Laufzeit-Rolle gelesen."""
    verweise: list[Verweis] = []
    for tenant in tenants:
        async with tenant_connection(engine, tenant) as connection:
            rows = await connection.execute(
                text("SELECT clip_key, created_at FROM hints WHERE clip_key IS NOT NULL")
            )
            verweise.extend(Verweis(key=row[0], created_at=row[1]) for row in rows)
    return verweise


async def entfernen_verwaiste(
    engine: AsyncEngine,
    store: ClipStore,
    tenants: Sequence[UUID],
    keys: Sequence[str],
) -> tuple[int, int]:
    """Löscht verwaiste Objekte. Je Mandant wird die Anzahl im Audit-Log festgehalten.

    Gibt (gelöscht, fehlgeschlagen) zurück. Schlüssel ohne bekannten Mandanten werden nicht
    angefasst und zählen als fehlgeschlagen.
    """
    bekannte = {str(tenant): tenant for tenant in tenants}
    je_mandant: dict[UUID, int] = {}
    fehlgeschlagen = 0
    for key in keys:
        tenant = bekannte.get(key.split("/", 1)[0])
        if tenant is None:
            fehlgeschlagen += 1
            continue
        try:
            await store.delete(key)
        except Exception:
            fehlgeschlagen += 1
            continue
        je_mandant[tenant] = je_mandant.get(tenant, 0) + 1
    for tenant, anzahl in je_mandant.items():
        async with tenant_connection(engine, tenant) as connection:
            await write_audit(
                connection,
                tenant_id=tenant,
                actor_user_id=None,
                action="speicher.verwaist_entfernt",
                target_type="tenant",
                target_id=str(tenant),
                payload={"anzahl": anzahl},
            )
    if fehlgeschlagen:
        log.error("speicherabgleich_entfernen_fehlgeschlagen", count=fehlgeschlagen)
    return sum(je_mandant.values()), fehlgeschlagen
