"""Übernahme der Keycloak-Anmeldeereignisse ins Audit-Log je Mandant.

Ablauf: Sperre setzen, Zeiger lesen, neue Ereignisse holen, jedem Benutzer mit Mandat einen
Eintrag schreiben, Zeiger setzen. Jeder Eintrag trägt die Prüfsumme des Ereignisses. Bricht ein
Lauf nach dem Schreiben ab, erzeugt der nächste Lauf deshalb keine Doppel. Die Sperre verhindert,
dass ein geplanter Lauf und ein Handstart gleichzeitig schreiben.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.audit import write_audit
from app.auth.anmeldungen import (
    AnmeldungsFehler,
    EreignisQuelle,
    KeycloakEreignis,
    auswahl,
    hole_ereignisse,
    neuer_zeiger,
    parse_ereignis,
)
from app.db.tenant import tenant_connection
from app.tenancy import resolve_memberships

RUECKBLICK_TAGE = 14
# Schlüssel für die Sperre (pg_try_advisory_lock). Nur diese Abholung nutzt ihn.
SPERRE = 4711001
AKTIONEN = {"LOGIN": "anmeldung.erfolgreich", "LOGIN_ERROR": "anmeldung.fehlgeschlagen"}


@dataclass(frozen=True, slots=True)
class Uebernahme:
    gelesen: int
    ungueltig: int
    neu: int
    eingetragen: int
    schon_erfasst: int
    ohne_mandant: int
    ohne_benutzer: int


async def uebernehmen(engine: AsyncEngine, quelle: EreignisQuelle, now: datetime) -> Uebernahme:
    """Führt einen Lauf aus. Ein zweiter gleichzeitiger Lauf bricht mit AnmeldungsFehler ab."""
    async with engine.connect() as sperre:
        gehalten = (
            await sperre.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": SPERRE})
        ).scalar_one()
        await sperre.commit()
        if not gehalten:
            raise AnmeldungsFehler("Eine andere Abholung läuft gerade.")
        try:
            return await _uebernehmen(engine, quelle, now)
        finally:
            await sperre.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": SPERRE})
            await sperre.commit()


async def _uebernehmen(engine: AsyncEngine, quelle: EreignisQuelle, now: datetime) -> Uebernahme:
    zeiger_ms, bekannt = await _lade_zeiger(engine)
    if zeiger_ms:
        ab = datetime.fromtimestamp(zeiger_ms / 1000, UTC)
    else:
        ab = now - timedelta(days=RUECKBLICK_TAGE)
    # Keycloak filtert nach Kalendertag. Ein Tag Überlappung fängt Ereignisse am Zeigertag ab.
    datum_ab = (ab - timedelta(days=1)).date()

    roh = await hole_ereignisse(quelle, datum_ab)
    ereignisse = [e for e in (parse_ereignis(eintrag) for eintrag in roh) if e is not None]
    neu = auswahl(ereignisse, zeiger_ms, bekannt)

    eingetragen = schon_erfasst = ohne_mandant = ohne_benutzer = 0
    for ereignis in neu:
        if ereignis.benutzer_id is None:
            ohne_benutzer += 1
            continue
        mandate = await resolve_memberships(engine, ereignis.benutzer_id)
        if not mandate:
            ohne_mandant += 1
            continue
        for tenant_id, user_id, _rolle in mandate:
            if await _ist_erfasst(engine, tenant_id, ereignis):
                schon_erfasst += 1
                continue
            await _eintragen(engine, tenant_id, user_id, ereignis)
            eingetragen += 1

    zeiger_neu, bekannt_neu = neuer_zeiger(neu, zeiger_ms, bekannt)
    if zeiger_neu != zeiger_ms or bekannt_neu != bekannt:
        await _schreibe_zeiger(engine, zeiger_neu, bekannt_neu)
    return Uebernahme(
        gelesen=len(roh),
        ungueltig=len(roh) - len(ereignisse),
        neu=len(neu),
        eingetragen=eingetragen,
        schon_erfasst=schon_erfasst,
        ohne_mandant=ohne_mandant,
        ohne_benutzer=ohne_benutzer,
    )


async def _lade_zeiger(engine: AsyncEngine) -> tuple[int, frozenset[str]]:
    async with engine.connect() as connection:
        row = (
            await connection.execute(
                text("SELECT zeitpunkt_ms, pruefsummen FROM keycloak_ereignis_zeiger WHERE id = 1")
            )
        ).one()
    return int(row[0]), frozenset(row[1] or [])


async def _schreibe_zeiger(engine: AsyncEngine, zeit_ms: int, summen: frozenset[str]) -> None:
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "UPDATE keycloak_ereignis_zeiger "
                "SET zeitpunkt_ms = :z, pruefsummen = CAST(:s AS text[]) WHERE id = 1"
            ),
            {"z": zeit_ms, "s": sorted(summen)},
        )


async def _ist_erfasst(engine: AsyncEngine, tenant_id: UUID, ereignis: KeycloakEreignis) -> bool:
    async with tenant_connection(engine, tenant_id) as connection:
        row = (
            await connection.execute(
                text(
                    "SELECT 1 FROM audit_log "
                    "WHERE action = :aktion AND payload->>'pruefsumme' = :summe LIMIT 1"
                ),
                {"aktion": AKTIONEN[ereignis.typ], "summe": ereignis.pruefsumme},
            )
        ).first()
    return row is not None


async def _eintragen(
    engine: AsyncEngine,
    tenant_id: UUID,
    user_id: UUID,
    ereignis: KeycloakEreignis,
) -> None:
    zeitpunkt = datetime.fromtimestamp(ereignis.zeit_ms / 1000, UTC).isoformat()
    async with tenant_connection(engine, tenant_id) as connection:
        await write_audit(
            connection,
            tenant_id=tenant_id,
            actor_user_id=user_id,
            action=AKTIONEN[ereignis.typ],
            target_type="user",
            target_id=str(user_id),
            payload={
                "zeitpunkt": zeitpunkt,
                "fehler": ereignis.fehler,
                "client": ereignis.client_id,
                "pruefsumme": ereignis.pruefsumme,
            },
        )
