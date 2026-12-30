"""Regressionstest für den Keycloak-Realm-Export (ADR-0002).

Ohne den Audience-Mapper trägt der Access-Token nur `aud: account`, und das Backend
lehnt jeden Aufruf mit 401 ab. Dieser Fehler ist bei einem echten Login aufgefallen.
Der Test prüft die Datei statt eines laufenden Keycloaks, damit er auch in der CI läuft.
"""

import json
from pathlib import Path
from typing import Any

REALM_FILE = Path(__file__).resolve().parents[2] / "infra" / "keycloak" / "realm-sentinel.json"


def _realm() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(REALM_FILE.read_text(encoding="utf-8"))
    return data


def _web_client(realm: dict[str, Any]) -> dict[str, Any]:
    clients = [c for c in realm["clients"] if c["clientId"] == "sentinel-web"]
    assert len(clients) == 1
    client: dict[str, Any] = clients[0]
    return client


def test_web_client_adds_sentinel_api_audience_to_access_token() -> None:
    mappers = _web_client(_realm())["protocolMappers"]
    audience = [m for m in mappers if m["protocolMapper"] == "oidc-audience-mapper"]

    assert len(audience) == 1
    config = audience[0]["config"]
    # included.custom.audience setzt einen frei gewählten Wert. included.client.audience
    # verlangt eine existierende Client-ID und hat die Audience hier nicht gesetzt.
    assert config["included.custom.audience"] == "sentinel-api"
    assert "included.client.audience" not in config
    assert config["access.token.claim"] == "true"
    assert config["id.token.claim"] == "false"


def test_web_client_is_public_with_pkce_s256() -> None:
    client = _web_client(_realm())

    assert client["publicClient"] is True
    assert "secret" not in client
    assert client["attributes"]["pkce.code.challenge.method"] == "S256"


def test_realm_roles_match_known_roles() -> None:
    from app.auth.models import KNOWN_ROLES

    role_names = {r["name"] for r in _realm()["roles"]["realm"]}
    assert role_names == set(KNOWN_ROLES)


def test_realm_contains_no_users_or_secrets() -> None:
    realm = _realm()
    assert "users" not in realm
    assert "credentials" not in json.dumps(realm)


def test_realm_records_login_events_for_the_audit() -> None:
    realm = _realm()
    assert realm["eventsEnabled"] is True
    assert set(realm["enabledEventTypes"]) == {"LOGIN", "LOGIN_ERROR"}
    # Keycloak speichert IP-Adressen in seinen Ereignissen. Die Frist begrenzt das (30 Tage).
    assert 0 < realm["eventsExpiration"] <= 30 * 24 * 3600
