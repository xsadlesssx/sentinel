"""Zustand eines Edge-Geräts aus letztem Kontakt und dem zuletzt gemeldeten Stand (ADR-0006).

Die Reihenfolge ist wichtig: Ein Gerät, das nie Kontakt hatte, ist „nie verbunden“. Ein Gerät, das
zu lange still ist, ist „keine Verbindung“, egal was es zuletzt meldete. Erst danach zählt die
Meldung des Geräts. Der Zustand wird beim Abruf berechnet und nicht gespeichert.
"""

from datetime import datetime, timedelta
from typing import Literal

Zustand = Literal["verbunden", "stoerung", "keine_verbindung", "nie_verbunden"]


def ermittle_zustand(
    letzter_kontakt: datetime | None,
    gemeldet: str | None,
    now: datetime,
    offline_nach: timedelta,
) -> Zustand:
    if letzter_kontakt is None:
        return "nie_verbunden"
    if now - letzter_kontakt > offline_nach:
        return "keine_verbindung"
    if gemeldet == "stoerung":
        return "stoerung"
    return "verbunden"
