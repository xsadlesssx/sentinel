"""Inhalt des Wissenskatalogs: Vollständigkeit, verbotene Begriffe, keine Personenmerkmale."""

from app.wissen.katalog import KATALOG_VERSION, RECHTSREGELN, TYPEN, typ_fuer

VERBOTEN = ("überführung", "täter", "dieb")
PERSONENMERKMALE = ("kleidung", "alter", "geschlecht", "herkunft")


def _alle_texte() -> list[str]:
    texte: list[str] = list(RECHTSREGELN)
    for typ in TYPEN:
        texte.extend([typ.bezeichnung, typ.beschreibung])
        texte.extend(typ.bedeutet_nicht)
        texte.extend(typ.pruefhinweise)
    return texte


def test_version_ist_gesetzt() -> None:
    assert KATALOG_VERSION == "1"


def test_schluessel_sind_eindeutig_und_gefunden() -> None:
    schluessel = [typ.schluessel for typ in TYPEN]
    assert len(schluessel) == len(set(schluessel))
    assert typ_fuer("auffaellige_bewegung") is not None
    assert typ_fuer("unbekannt") is None


def test_jeder_typ_hat_einordnung_und_pruefhinweise() -> None:
    for typ in TYPEN:
        assert typ.beschreibung
        assert typ.bedeutet_nicht
        assert typ.pruefhinweise


def test_keine_verbotenen_begriffe() -> None:
    for text in _alle_texte():
        for word in VERBOTEN:
            assert word not in text.lower(), text


def test_regeln_nennen_keine_personenmerkmale_als_auswertungsmerkmal() -> None:
    # Die Regeln verbieten diese Merkmale. Sie dürfen sie nennen, aber nicht als Zusatzinfo.
    for typ in TYPEN:
        for text in (typ.beschreibung, *typ.pruefhinweise):
            for merkmal in PERSONENMERKMALE:
                assert merkmal not in text.lower(), text
