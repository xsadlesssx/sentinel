"""Wissenskatalog als versionierte Liste im Code.

Jede Änderung am Text ist eine Produktänderung und braucht eine neue Version. Die Texte
dürfen keine Personenmerkmale und keine verbotenen Begriffe enthalten (CLAUDE.md).
"""

from dataclasses import dataclass

KATALOG_VERSION = "1"


@dataclass(frozen=True, slots=True)
class HinweisTyp:
    schluessel: str
    bezeichnung: str
    beschreibung: str
    bedeutet_nicht: tuple[str, ...]
    pruefhinweise: tuple[str, ...]


RECHTSREGELN: tuple[str, ...] = (
    "Ein Hinweis ist kein Befund.",
    "Entscheiden darf nur ein Mensch. Das System trifft keine Entscheidung über Personen.",
    "Hinweise enthalten keine Angaben zu Kleidung, Aussehen, Alter, Geschlecht oder Herkunft. "
    "Es findet keine Gesichtserkennung statt.",
    "Clips werden nur für die Prüfung eines konkreten Hinweises geöffnet. Jeder Abruf wird "
    "protokolliert.",
    "Ein Hinweis ohne erkennbaren Anlass wird verworfen. Das ist ein vollwertiges Ergebnis.",
)

TYPEN: tuple[HinweisTyp, ...] = (
    HinweisTyp(
        schluessel="auffaellige_bewegung",
        bezeichnung="Hinweis auf auffällige Bewegung, bitte prüfen",
        beschreibung=(
            "Das Edge-Gerät hat in einer festgelegten Zone über einen Zeitraum eine deutliche "
            "Veränderung im Bild gemessen. Gemessen werden Helligkeitsänderungen einzelner "
            "Bildpunkte. Die Ursache wird nicht bestimmt."
        ),
        bedeutet_nicht=(
            "Es ist kein Nachweis für ein Fehlverhalten.",
            "Es wird niemand erkannt oder identifiziert.",
            "Die Ursache ist unbekannt. Sie kann harmlos sein, etwa Reinigung, Umräumen "
            "oder ein Wechsel von Licht und Schatten.",
        ),
        pruefhinweise=(
            "Den Clip nur öffnen, wenn die Prüfung es erfordert.",
            "Zone und Zeitraum aus dem Hinweis lesen. Nicht nach Personen suchen.",
            "Ohne erkennbaren Anlass verwerfen. Notiz kurz und sachlich halten, ohne "
            "Personenangaben.",
        ),
    ),
)


def typ_fuer(schluessel: str) -> HinweisTyp | None:
    return next((typ for typ in TYPEN if typ.schluessel == schluessel), None)
