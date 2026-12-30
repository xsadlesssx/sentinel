"""Betriebsbefehle. Aufruf im Verzeichnis backend/ mit `uv run python -m app.jobs.cli`.

Befehle:
- geraet-anlegen: legt Kamera und Edge-Gerät an und zeigt den Token genau einmal an.
- aufbewahrung: löscht abgelaufene Hinweise eines Mandanten oder mit --alle aller Mandanten.
- speicher-abgleich: findet verwaiste Clip-Objekte und Hinweise ohne Objekt. Löscht nur mit
  --entfernen und nur Objekte, die älter als die Schonfrist (mindestens 1 Stunde) sind.
- anmeldungen-uebernehmen: übernimmt Keycloak-Anmeldeereignisse ins Audit-Log. Braucht
  SENTINEL_KEYCLOAK_EVENTS_CLIENT_SECRET, siehe infra/keycloak/README.md.
- mandant-anlegen, benutzer-zuordnen: Einrichtung mit der Besitzer-Verbindung
  (SENTINEL_MIGRATION_DATABASE_URL), siehe app/jobs/admin.py.
Die Befehle nutzen SENTINEL_DATABASE_URL (Laufzeit-Rolle, RLS aktiv). Tokens werden nicht
gespeichert.
"""

import argparse
import asyncio
import secrets
import sys
from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
from sqlalchemy import text

from app.auth.anmeldungen import AnmeldungsFehler, KeycloakAdmin
from app.auth.anmeldungen_uebernahme import uebernehmen
from app.config import get_settings
from app.datenschutz.retention import purge_expired
from app.datenschutz.speicherabgleich import abgleichen, entfernen_verwaiste, lade_verweise
from app.db.engine import create_engine
from app.db.tenant import tenant_connection
from app.edge.device import token_hash
from app.jobs.admin import (
    ROLLEN,
    AdminError,
    run_assign_member,
    run_create_tenant,
    run_list_tenants,
)
from app.storage import build_clip_store


async def _register_device(tenant: UUID, camera_name: str, device_name: str) -> tuple[str, str]:
    settings = get_settings()
    if settings.database_url is None:
        raise SystemExit("SENTINEL_DATABASE_URL ist nicht gesetzt.")
    engine = create_engine(settings.database_url)
    token = secrets.token_urlsafe(32)
    try:
        async with tenant_connection(engine, tenant) as connection:
            camera = await connection.execute(
                text("INSERT INTO cameras (tenant_id, name) VALUES (:t, :n) RETURNING id"),
                {"t": tenant, "n": camera_name},
            )
            camera_id = camera.scalar_one()
            await connection.execute(
                text(
                    "INSERT INTO edge_devices (tenant_id, camera_id, name, token_hash) "
                    "VALUES (:t, :c, :n, :h)"
                ),
                {"t": tenant, "c": camera_id, "n": device_name, "h": token_hash(token)},
            )
    finally:
        await engine.dispose()
    return str(camera_id), token


async def _run_retention(tenant: UUID) -> int:
    settings = get_settings()
    if settings.database_url is None:
        raise SystemExit("SENTINEL_DATABASE_URL ist nicht gesetzt.")
    engine = create_engine(settings.database_url)
    try:
        result = await purge_expired(engine, build_clip_store(settings), tenant, datetime.now(UTC))
    finally:
        await engine.dispose()
    print(f"Hinweise gelöscht: {result.hints_deleted}")
    print(f"Clips gelöscht: {result.clips_deleted}, fehlgeschlagen: {result.clips_failed}")
    return 1 if result.clips_failed else 0


async def _run_retention_all() -> int:
    tenants = await run_list_tenants()
    print(f"Mandanten: {len(tenants)}")
    status = 0
    for tenant in tenants:
        print(f"Mandant {tenant}:")
        status = max(status, await _run_retention(tenant))
    return status


async def _run_anmeldungen() -> int:
    settings = get_settings()
    if settings.database_url is None:
        raise SystemExit("SENTINEL_DATABASE_URL ist nicht gesetzt.")
    issuer = settings.oidc_issuer
    geheimnis = settings.keycloak_events_client_secret
    if not issuer or "/realms/" not in issuer or geheimnis is None:
        print(
            "Die Abholung ist nicht eingerichtet: OIDC-Issuer und "
            "SENTINEL_KEYCLOAK_EVENTS_CLIENT_SECRET werden gebraucht."
        )
        return 2
    basis, realm = issuer.rstrip("/").rsplit("/realms/", 1)
    engine = create_engine(settings.database_url)
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(15.0)) as http:
            quelle = KeycloakAdmin(
                basis, realm, settings.keycloak_events_client_id, geheimnis.get_secret_value(), http
            )
            ergebnis = await uebernehmen(engine, quelle, datetime.now(UTC))
    except AnmeldungsFehler as exc:
        print(exc)
        return 1
    finally:
        await engine.dispose()
    print(f"Gelesen: {ergebnis.gelesen}, ungültig: {ergebnis.ungueltig}, neu: {ergebnis.neu}")
    print(f"Eingetragen: {ergebnis.eingetragen}, schon erfasst: {ergebnis.schon_erfasst}")
    print(f"Ohne Mandat: {ergebnis.ohne_mandant}, ohne Benutzer: {ergebnis.ohne_benutzer}")
    return 0


async def _run_speicherabgleich(schonfrist_stunden: float, entfernen: bool) -> int:
    settings = get_settings()
    if settings.database_url is None:
        raise SystemExit("SENTINEL_DATABASE_URL ist nicht gesetzt.")
    store = build_clip_store(settings)
    if store is None:
        raise SystemExit("Objektspeicher ist nicht konfiguriert.")
    # Erst den Speicher listen, dann die Verweise lesen (siehe app/datenschutz/speicherabgleich.py).
    objekte = await store.list_objects()
    now = datetime.now(UTC)
    tenants = await run_list_tenants()
    engine = create_engine(settings.database_url)
    fehlgeschlagen = 0
    try:
        verweise = await lade_verweise(engine, tenants)
        ergebnis = abgleichen(objekte, verweise, now, timedelta(hours=schonfrist_stunden))
        print(f"Objekte im Speicher: {ergebnis.objekte}")
        print(f"Mit Hinweis: {ergebnis.referenziert}")
        print(f"Verwaist (älter als {schonfrist_stunden:g} h): {len(ergebnis.verwaist)}")
        print(f"Frisch, noch nicht gewertet: {ergebnis.frisch}")
        print(f"Hinweise ohne Objekt: {len(ergebnis.fehlend)}")
        if entfernen and ergebnis.verwaist:
            geloescht, fehlgeschlagen = await entfernen_verwaiste(
                engine, store, tenants, ergebnis.verwaist
            )
            print(f"Entfernt: {geloescht}, fehlgeschlagen: {fehlgeschlagen}")
        elif ergebnis.verwaist:
            print("Zum Entfernen --entfernen angeben.")
    finally:
        await engine.dispose()
    return 1 if ergebnis.fehlend or fehlgeschlagen else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sentinel-cli")
    sub = parser.add_subparsers(dest="command", required=True)

    register = sub.add_parser("geraet-anlegen", help="Kamera und Edge-Gerät anlegen")
    register.add_argument("--tenant", type=UUID, required=True)
    register.add_argument("--kamera", required=True, help="Anzeigename der Kamera")
    register.add_argument("--geraet", required=True, help="Anzeigename des Geräts")

    retention = sub.add_parser("aufbewahrung", help="Abgelaufene Hinweise löschen")
    scope = retention.add_mutually_exclusive_group(required=True)
    scope.add_argument("--tenant", type=UUID, help="genau ein Mandant")
    scope.add_argument("--alle", action="store_true", help="alle Mandanten nacheinander")

    tenant_cmd = sub.add_parser("mandant-anlegen", help="Mandant anlegen (Besitzer-Verbindung)")
    tenant_cmd.add_argument("--name", required=True, help="Anzeigename des Mandanten")

    member = sub.add_parser("benutzer-zuordnen", help="Benutzer einem Mandanten zuordnen")
    member.add_argument("--tenant", type=UUID, required=True)
    member.add_argument("--subject", required=True, help="OIDC-Subject-ID aus Keycloak")
    member.add_argument("--rolle", required=True, choices=ROLLEN)

    sub.add_parser(
        "anmeldungen-uebernehmen",
        help="Keycloak-Anmeldeereignisse ins Audit-Log übernehmen",
    )

    orphans = sub.add_parser(
        "speicher-abgleich", help="Verwaiste Clip-Objekte und Hinweise ohne Objekt finden"
    )
    orphans.add_argument(
        "--schonfrist-stunden",
        type=float,
        default=24.0,
        help="Mindestalter in Stunden, mindestens 1",
    )
    orphans.add_argument("--entfernen", action="store_true", help="verwaiste Objekte löschen")

    args = parser.parse_args(argv)
    if args.command == "mandant-anlegen":
        try:
            tenant_id = asyncio.run(run_create_tenant(args.name))
        except AdminError as exc:
            print(exc)
            return 2
        print(f"Mandant angelegt: {tenant_id}")
        return 0
    if args.command == "benutzer-zuordnen":
        try:
            asyncio.run(run_assign_member(args.tenant, args.subject, args.rolle))
        except AdminError as exc:
            print(exc)
            return 2
        print(f"Zuordnung gesetzt: Rolle {args.rolle}")
        return 0
    if args.command == "geraet-anlegen":
        camera_id, token = asyncio.run(_register_device(args.tenant, args.kamera, args.geraet))
        print("Gerät angelegt. Der Token wird nur jetzt angezeigt und nicht gespeichert:")
        print(f"SENTINEL_EDGE_CAMERA_ID={camera_id}")
        print(f"SENTINEL_EDGE_DEVICE_TOKEN={token}")
        return 0
    if args.command == "anmeldungen-uebernehmen":
        return asyncio.run(_run_anmeldungen())
    if args.command == "speicher-abgleich":
        if args.schonfrist_stunden < 1:
            print("Die Schonfrist muss mindestens 1 Stunde betragen.")
            return 2
        return asyncio.run(_run_speicherabgleich(args.schonfrist_stunden, args.entfernen))
    if args.alle:
        return asyncio.run(_run_retention_all())
    return asyncio.run(_run_retention(args.tenant))


if __name__ == "__main__":
    sys.exit(main())
