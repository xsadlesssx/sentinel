"""Zustandsregeln für Edge-Geräte ohne Datenbank."""

from datetime import UTC, datetime, timedelta

from app.kameras.zustand import ermittle_zustand

NOW = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)
OFFLINE = timedelta(minutes=5)


def test_ohne_kontakt_ist_nie_verbunden() -> None:
    assert ermittle_zustand(None, "stoerung", NOW, OFFLINE) == "nie_verbunden"


def test_zu_lange_still_ist_keine_verbindung_egal_was_gemeldet_wurde() -> None:
    assert (
        ermittle_zustand(NOW - timedelta(minutes=6), "laeuft", NOW, OFFLINE) == "keine_verbindung"
    )
    assert (
        ermittle_zustand(NOW - timedelta(minutes=6), "stoerung", NOW, OFFLINE) == "keine_verbindung"
    )


def test_stoerung_gilt_nur_bei_aktivem_kontakt() -> None:
    assert ermittle_zustand(NOW - timedelta(minutes=1), "stoerung", NOW, OFFLINE) == "stoerung"


def test_aktiver_kontakt_ohne_meldung_ist_verbunden() -> None:
    assert ermittle_zustand(NOW, None, NOW, OFFLINE) == "verbunden"
    assert ermittle_zustand(NOW - timedelta(minutes=1), "laeuft", NOW, OFFLINE) == "verbunden"


def test_genau_an_der_grenze_ist_noch_verbunden() -> None:
    assert ermittle_zustand(NOW - OFFLINE, None, NOW, OFFLINE) == "verbunden"
