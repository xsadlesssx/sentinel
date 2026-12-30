"""Logik der Keycloak-Abholung ohne Datenbank: Auswahl, Zeiger, Seitenlesen und Admin-API."""

import asyncio
from collections.abc import Callable
from datetime import date
from typing import Any

import httpx
import pytest

from app.auth.anmeldungen import (
    MAX_SEITEN,
    SEITENGROESSE,
    AnmeldungsFehler,
    KeycloakAdmin,
    KeycloakEreignis,
    auswahl,
    hole_ereignisse,
    neuer_zeiger,
    parse_ereignis,
)

DATUM = date(2026, 12, 1)
GEHEIMNIS = "unit-test-geheimnis-0123456789"


def _ereignis(
    zeit: int,
    *,
    typ: str = "LOGIN",
    sitzung: str = "s1",
    benutzer: str | None = "u1",
    fehler: str | None = None,
) -> KeycloakEreignis:
    return KeycloakEreignis(
        zeit_ms=zeit,
        typ=typ,
        benutzer_id=benutzer,
        sitzung=sitzung,
        client_id="sentinel-web",
        fehler=fehler,
    )


def test_parse_uebernimmt_keine_ip_und_keine_namen() -> None:
    eintrag = {
        "time": 1000,
        "type": "LOGIN",
        "userId": "u1",
        "sessionId": "s1",
        "clientId": "sentinel-web",
        "ipAddress": "203.0.113.7",
        "details": {"username": "beispiel.name"},
    }
    ereignis = parse_ereignis(eintrag)
    assert ereignis is not None
    assert "203.0.113.7" not in repr(ereignis)
    assert "beispiel.name" not in repr(ereignis)


@pytest.mark.parametrize(
    "eintrag",
    [
        None,
        "text",
        {"type": "LOGIN"},
        {"time": True, "type": "LOGIN"},
        {"time": -1, "type": "LOGIN"},
    ],
)
def test_parse_verwirft_unbrauchbare_eintraege(eintrag: object) -> None:
    assert parse_ereignis(eintrag) is None


def test_parse_kuerzt_lange_fehlertexte() -> None:
    ereignis = parse_ereignis({"time": 1, "type": "LOGIN_ERROR", "error": "x" * 500})
    assert ereignis is not None
    assert ereignis.fehler is not None
    assert len(ereignis.fehler) == 120


def test_pruefsumme_ist_stabil_und_enthaelt_keine_sitzung() -> None:
    erste = _ereignis(1000, sitzung="sitzung-geheim-42")
    zweite = _ereignis(1000, sitzung="sitzung-geheim-42")
    assert erste.pruefsumme == zweite.pruefsumme
    assert len(erste.pruefsumme) == 24
    assert "sitzung-geheim-42" not in erste.pruefsumme
    assert _ereignis(1000, sitzung="andere").pruefsumme != erste.pruefsumme


def test_auswahl_nimmt_nur_anmeldungen_nach_dem_zeiger() -> None:
    alt = _ereignis(900, sitzung="alt")
    am_zeiger_bekannt = _ereignis(1000, sitzung="bekannt")
    am_zeiger_neu = _ereignis(1000, sitzung="neu")
    spaeter = _ereignis(1100, sitzung="spaeter")
    abmeldung = _ereignis(1200, typ="LOGOUT", sitzung="ab")
    bekannt = frozenset({am_zeiger_bekannt.pruefsumme})

    ergebnis = auswahl([spaeter, abmeldung, alt, am_zeiger_neu, am_zeiger_bekannt], 1000, bekannt)

    assert [e.zeit_ms for e in ergebnis] == [1000, 1100]
    assert ergebnis[0].sitzung == "neu"


def test_auswahl_ohne_zeiger_nimmt_alles_an_anmeldungen() -> None:
    ereignisse = [_ereignis(5, sitzung="a"), _ereignis(3, typ="LOGIN_ERROR", sitzung="b")]
    ergebnis = auswahl(ereignisse, 0, frozenset())
    assert [e.zeit_ms for e in ergebnis] == [3, 5]


def test_neuer_zeiger_bleibt_ohne_neue_ereignisse() -> None:
    bekannt = frozenset({"x"})
    assert neuer_zeiger([], 1000, bekannt) == (1000, bekannt)


def test_neuer_zeiger_rueckt_auf_das_spaeteste_vor() -> None:
    verarbeitet = [
        _ereignis(1100, sitzung="a"),
        _ereignis(1200, sitzung="b"),
        _ereignis(1200, sitzung="c"),
    ]
    zeit, summen = neuer_zeiger(verarbeitet, 1000, frozenset({"alt"}))
    assert zeit == 1200
    assert summen == frozenset({verarbeitet[1].pruefsumme, verarbeitet[2].pruefsumme})


def test_neuer_zeiger_behaelt_bekannte_summen_bei_gleicher_zeit() -> None:
    alt = _ereignis(1000, sitzung="a")
    neu = _ereignis(1000, sitzung="b")
    zeit, summen = neuer_zeiger([neu], 1000, frozenset({alt.pruefsumme}))
    assert zeit == 1000
    assert summen == frozenset({alt.pruefsumme, neu.pruefsumme})


class _Quelle:
    def __init__(self, seiten: list[list[object]]) -> None:
        self._seiten = seiten
        self.aufrufe: list[int] = []

    async def seite(self, datum_ab: date, erste: int) -> list[object]:
        self.aufrufe.append(erste)
        nummer = erste // SEITENGROESSE
        return self._seiten[nummer] if nummer < len(self._seiten) else []


def test_hole_ereignisse_liest_bis_zur_kurzen_seite() -> None:
    voll: list[object] = [{"time": i, "type": "LOGIN"} for i in range(SEITENGROESSE)]
    kurz: list[object] = [{"time": 999, "type": "LOGIN"}]
    quelle = _Quelle([voll, kurz])

    roh = asyncio.run(hole_ereignisse(quelle, DATUM))

    assert len(roh) == SEITENGROESSE + 1
    assert quelle.aufrufe == [0, SEITENGROESSE]


def test_hole_ereignisse_bricht_bei_zu_vielen_ab() -> None:
    voll: list[object] = [{"time": 1, "type": "LOGIN"}] * SEITENGROESSE
    quelle = _Quelle([voll] * (MAX_SEITEN + 5))
    with pytest.raises(AnmeldungsFehler):
        asyncio.run(hole_ereignisse(quelle, DATUM))


def _admin(
    antwort: Callable[[httpx.Request], httpx.Response],
    zeit: Callable[[], float] = lambda: 0.0,
) -> tuple[KeycloakAdmin, httpx.AsyncClient, list[httpx.Request]]:
    anfragen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        anfragen.append(request)
        return antwort(request)

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    admin = KeycloakAdmin(
        "http://kc.test", "sentinel", "sentinel-audit", GEHEIMNIS, http, clock=zeit
    )
    return admin, http, anfragen


def _antwort_mit_token(request: httpx.Request) -> httpx.Response:
    if request.url.path.endswith("/protocol/openid-connect/token"):
        return httpx.Response(200, json={"access_token": "t-1", "expires_in": 300})
    return httpx.Response(200, json=[{"time": 5, "type": "LOGIN", "userId": "u1"}])


def test_holt_token_und_liest_ereignisse_mit_filter() -> None:
    async def lauf() -> list[httpx.Request]:
        admin, http, anfragen = _admin(_antwort_mit_token)
        async with http:
            await admin.seite(DATUM, 0)
            await admin.seite(DATUM, SEITENGROESSE)
        return anfragen

    anfragen = asyncio.run(lauf())
    token = [r for r in anfragen if r.url.path.endswith("/token")]
    events = [r for r in anfragen if r.url.path.endswith("/events")]

    assert len(token) == 1
    assert b"client_secret=" in token[0].content
    assert len(events) == 2
    ziel = events[0]
    assert ziel.headers["Authorization"] == "Bearer t-1"
    assert ziel.url.params.get_list("type") == ["LOGIN", "LOGIN_ERROR"]
    assert ziel.url.params["dateFrom"] == "2026-12-01"
    assert ziel.url.params["first"] == "0"
    assert ziel.url.params["max"] == str(SEITENGROESSE)
    assert GEHEIMNIS not in str(ziel.url)
    assert GEHEIMNIS not in ziel.headers["Authorization"]


def test_erneuert_den_token_nach_ablauf() -> None:
    zeit = [0.0]

    async def lauf() -> list[httpx.Request]:
        admin, http, anfragen = _admin(_antwort_mit_token, lambda: zeit[0])
        async with http:
            await admin.seite(DATUM, 0)
            zeit[0] = 300.0
            await admin.seite(DATUM, 0)
        return anfragen

    anfragen = asyncio.run(lauf())
    assert len([r for r in anfragen if r.url.path.endswith("/token")]) == 2


def test_ablehnung_des_dienstkontos_nennt_status_aber_kein_geheimnis() -> None:
    def abgelehnt(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "unauthorized_client"})

    async def lauf() -> str:
        admin, http, _ = _admin(abgelehnt)
        async with http:
            with pytest.raises(AnmeldungsFehler) as fehler:
                await admin.seite(DATUM, 0)
        return str(fehler.value)

    meldung = asyncio.run(lauf())
    assert "HTTP 401" in meldung
    assert GEHEIMNIS not in meldung


def test_nicht_erreichbar_wird_als_fehler_gemeldet() -> None:
    def verbindung_fehlt(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("verbindung abgelehnt", request=request)

    async def lauf() -> str:
        admin, http, _ = _admin(verbindung_fehlt)
        async with http:
            with pytest.raises(AnmeldungsFehler) as fehler:
                await admin.seite(DATUM, 0)
        return str(fehler.value)

    assert "nicht erreichbar" in asyncio.run(lauf())


@pytest.mark.parametrize("token_antwort", [{"kein": "token"}, "text"])
def test_unerwartete_token_antwort_ist_fehler(token_antwort: Any) -> None:
    def antwort(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=token_antwort)

    async def lauf() -> None:
        admin, http, _ = _admin(antwort)
        async with http:
            await admin.seite(DATUM, 0)

    with pytest.raises(AnmeldungsFehler):
        asyncio.run(lauf())


def test_unerwartete_ereignisantwort_ist_fehler() -> None:
    def antwort(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "t", "expires_in": 600})
        return httpx.Response(200, json={"events": []})

    async def lauf() -> None:
        admin, http, _ = _admin(antwort)
        async with http:
            await admin.seite(DATUM, 0)

    with pytest.raises(AnmeldungsFehler):
        asyncio.run(lauf())
