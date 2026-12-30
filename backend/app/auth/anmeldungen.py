"""Anmeldeereignisse aus Keycloak abholen.

Keycloak speichert Anmeldungen und Fehlschläge im Realm. Die Zentrale holt sie über die Admin-API
mit einem eigenen Dienstkonto (Rolle `view-events`). IP-Adressen werden nicht übernommen.
Gespeichert werden Zeitpunkt, Art, Benutzer, Fehlercode, Client und eine gekürzte Prüfsumme.
Die Benutzer-ID ist die OIDC-Subject-ID (`sub`), so wie sie in der Mitgliedschaft steht.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol

import httpx

EREIGNIS_TYPEN = ("LOGIN", "LOGIN_ERROR")
SEITENGROESSE = 100
MAX_SEITEN = 50
_TEXT_GRENZE = 120


class AnmeldungsFehler(Exception):
    """Die Abholung ist fehlgeschlagen. Die Meldung enthält keine Zugangsdaten."""


@dataclass(frozen=True, slots=True)
class KeycloakEreignis:
    zeit_ms: int
    typ: str
    benutzer_id: str | None
    sitzung: str | None
    client_id: str | None
    fehler: str | None

    @property
    def pruefsumme(self) -> str:
        """Gekürzter Hash aller Felder. Er dient als Schlüssel für Dubletten.

        Die Sitzungs-ID fließt nur in den Hash ein. Sie wird weder gespeichert noch ins
        Audit-Log geschrieben.
        """
        teile = [
            str(self.zeit_ms),
            self.typ,
            self.benutzer_id or "",
            self.sitzung or "",
            self.client_id or "",
            self.fehler or "",
        ]
        return hashlib.sha256("|".join(teile).encode("utf-8")).hexdigest()[:24]


def _text(wert: object) -> str | None:
    if isinstance(wert, str) and wert:
        return wert[:_TEXT_GRENZE]
    return None


def parse_ereignis(eintrag: object) -> KeycloakEreignis | None:
    """Liest ein Ereignis aus der Antwort. Unbrauchbare Einträge geben None zurück."""
    if not isinstance(eintrag, dict):
        return None
    zeit = eintrag.get("time")
    typ = eintrag.get("type")
    if not isinstance(zeit, int) or isinstance(zeit, bool) or zeit < 0 or not isinstance(typ, str):
        return None
    return KeycloakEreignis(
        zeit_ms=zeit,
        typ=typ,
        benutzer_id=_text(eintrag.get("userId")),
        sitzung=_text(eintrag.get("sessionId")),
        client_id=_text(eintrag.get("clientId")),
        fehler=_text(eintrag.get("error")),
    )


def auswahl(
    ereignisse: Sequence[KeycloakEreignis],
    zeiger_ms: int,
    bekannt: frozenset[str],
) -> list[KeycloakEreignis]:
    """Neue Anmelde-Ereignisse, nach Zeit sortiert. Am Zeiger zählt nur, was noch fehlt."""
    neu = [
        e
        for e in ereignisse
        if e.typ in EREIGNIS_TYPEN
        and (e.zeit_ms > zeiger_ms or (e.zeit_ms == zeiger_ms and e.pruefsumme not in bekannt))
    ]
    return sorted(neu, key=lambda e: (e.zeit_ms, e.pruefsumme))


def neuer_zeiger(
    verarbeitet: Sequence[KeycloakEreignis],
    zeiger_ms: int,
    bekannt: frozenset[str],
) -> tuple[int, frozenset[str]]:
    """Zeiger nach einem Lauf: spätester verarbeiteter Zeitpunkt und die Prüfsummen dort."""
    if not verarbeitet:
        return zeiger_ms, bekannt
    hoechst = max(e.zeit_ms for e in verarbeitet)
    summen = {e.pruefsumme for e in verarbeitet if e.zeit_ms == hoechst}
    if hoechst == zeiger_ms:
        summen |= bekannt
    return hoechst, frozenset(summen)


class EreignisQuelle(Protocol):
    async def seite(self, datum_ab: date, erste: int) -> list[object]: ...


async def hole_ereignisse(quelle: EreignisQuelle, datum_ab: date) -> list[object]:
    """Liest alle Seiten ab dem Datum. Bei zu vielen Ereignissen wird nichts übernommen."""
    alle: list[object] = []
    for nummer in range(MAX_SEITEN):
        seite = await quelle.seite(datum_ab, nummer * SEITENGROESSE)
        alle.extend(seite)
        if len(seite) < SEITENGROESSE:
            return alle
    raise AnmeldungsFehler(
        "Zu viele Ereignisse seit dem letzten Lauf. Die Abholung wurde abgebrochen."
    )


class KeycloakAdmin:
    """Abholung über die Admin-API. Anmeldung des Dienstkontos mit Client Credentials."""

    def __init__(
        self,
        base_url: str,
        realm: str,
        client_id: str,
        client_secret: str,
        http: httpx.AsyncClient,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._realm = realm
        self._client_id = client_id
        self._client_secret = client_secret
        self._http = http
        self._clock = clock
        self._token: str | None = None
        self._token_bis = 0.0

    async def _zugriff(self) -> str:
        if self._token is not None and self._clock() < self._token_bis:
            return self._token
        antwort = await self._anfrage(
            "POST",
            f"{self._base}/realms/{self._realm}/protocol/openid-connect/token",
            fehler="Das Dienstkonto konnte sich nicht anmelden",
            data={
                "grant_type": "client_credentials",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
            },
        )
        body = _json(antwort)
        if not isinstance(body, dict):
            raise AnmeldungsFehler("Unerwartete Antwort von Keycloak.")
        token = body.get("access_token")
        lebensdauer = body.get("expires_in")
        if not isinstance(token, str) or not isinstance(lebensdauer, int):
            raise AnmeldungsFehler("Unerwartete Antwort von Keycloak.")
        self._token = token
        self._token_bis = self._clock() + max(lebensdauer - 30, 0)
        return token

    async def seite(self, datum_ab: date, erste: int) -> list[object]:
        token = await self._zugriff()
        params: list[tuple[str, str]] = [("type", typ) for typ in EREIGNIS_TYPEN]
        params += [
            ("dateFrom", datum_ab.isoformat()),
            ("first", str(erste)),
            ("max", str(SEITENGROESSE)),
        ]
        antwort = await self._anfrage(
            "GET",
            f"{self._base}/admin/realms/{self._realm}/events",
            fehler="Die Ereignisse konnten nicht gelesen werden",
            params=params,
            headers={"Authorization": f"Bearer {token}"},
        )
        body = _json(antwort)
        if not isinstance(body, list):
            raise AnmeldungsFehler("Unerwartete Antwort von Keycloak.")
        return list(body)

    async def _anfrage(
        self,
        methode: str,
        url: str,
        *,
        fehler: str,
        **kwargs: Any,
    ) -> httpx.Response:
        try:
            antwort = await self._http.request(methode, url, **kwargs)
        except httpx.HTTPError as exc:
            raise AnmeldungsFehler("Keycloak ist nicht erreichbar.") from exc
        if antwort.status_code != 200:
            raise AnmeldungsFehler(f"{fehler} (HTTP {antwort.status_code}).")
        return antwort


def _json(antwort: httpx.Response) -> object:
    try:
        return antwort.json()
    except ValueError as exc:
        raise AnmeldungsFehler("Unerwartete Antwort von Keycloak.") from exc
