"""Sucht im Repo nach typischen Geheimnissen. Nur Standardbibliothek, kein Download.

Geprüft werden alle Dateien, die Git kennt oder die nicht ignoriert sind. Ausgegeben werden Ort,
Art des Fundes und ein Kurz-Hash des Werts, nie der Wert selbst. Der Lauf endet mit 1, wenn
ein ungeprüfter Fund vorliegt.

Platzhalter wie `<...>`, `ci-only-`, `example`, `changeme` und `dummy` gelten nicht als Fund.
Geprüfte Test- und Beispielwerte stehen in AUSNAHMEN, zusammen mit dem Kurz-Hash. Ändert sich
der Wert, wird er wieder gemeldet. Das ist eine Schutzschicht, kein Ersatz für eine Prüfung.
"""

from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
MAX_BYTES = 1_000_000
PLATZHALTER = ("<", "ci-only-", "example", "changeme", "dummy", "placeholder", "your-", "${")

# Geprüfte Ausnahmen: relativer Pfad -> Kurz-Hashes der gefundenen Werte.
AUSNAHMEN: dict[str, frozenset[str]] = {
    # Beispielwert für alle Schlüssel in den Beispieldateien (Platzhalter, kein Zugang).
    "backend/.env.example": frozenset({"6923580a04c7"}),
    "infra/compose/.env.example": frozenset({"6923580a04c7"}),
    # Synthetischer Schlüssel für Tests (Bytes 0 bis 31).
    "backend/tests/integration/test_edge_hinweise_flow.py": frozenset({"905f28def18e"}),
    # Derselbe synthetische Testschlüssel (Bytes 0 bis 31) in der Kamerastatus-Prüfung.
    "backend/tests/integration/test_kameras_status.py": frozenset({"905f28def18e"}),
    # Fester Testwert für eine Datenbank-URL ohne echten Host.
    "backend/tests/test_config.py": frozenset({"addb0f5e7826"}),
}

MUSTER: dict[str, re.Pattern[str]] = {
    "AWS-Zugriffsschlüssel": re.compile(r"AKIA[0-9A-Z]{16}"),
    "Privater Schlüssel": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |)PRIVATE KEY-----"),
    "Datenbank-URL mit Passwort": re.compile(
        r"postgres(?:ql)?(?:\+asyncpg)?://[^:/\s'\"]+:([^@\s'\"]+)@"
    ),
    "Zugewiesenes Geheimnis": re.compile(
        r"(?i)(?:password|passwd|secret|api[_-]?key|token|clip[_-]?key)"
        r"\s*[:=]\s*['\"]?([A-Za-z0-9+/=_\-]{16,})"
    ),
}


def _dateien() -> list[Path]:
    ausgabe = subprocess.run(
        ["git", "-C", str(RAIZ), "ls-files", "--cached", "--others", "--exclude-standard"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [RAIZ / zeile for zeile in ausgabe.splitlines() if zeile.strip()]


def _ist_platzhalter(wert: str) -> bool:
    return any(marke in wert for marke in PLATZHALTER) or len(set(wert)) <= 3


def _kurz_hash(wert: str) -> str:
    return hashlib.sha256(wert.encode("utf-8")).hexdigest()[:12]


def funde() -> Iterator[tuple[str, int, str, str]]:
    """Liefert (Pfad, Zeile, Art, Kurz-Hash). Der Wert selbst verlässt diese Funktion nicht."""
    for pfad in _dateien():
        if not pfad.is_file() or pfad.stat().st_size > MAX_BYTES:
            continue
        roh = pfad.read_bytes()
        if b"\x00" in roh:
            continue
        relativ = pfad.relative_to(RAIZ).as_posix()
        for nummer, zeile in enumerate(roh.decode("utf-8", errors="replace").splitlines(), 1):
            for art, muster in MUSTER.items():
                for treffer in muster.finditer(zeile):
                    wert = treffer.group(1) if treffer.lastindex else treffer.group(0)
                    if _ist_platzhalter(wert):
                        continue
                    yield relativ, nummer, art, _kurz_hash(wert)


def scan() -> tuple[list[str], int]:
    ungeprueft: list[str] = []
    geprueft = 0
    for relativ, nummer, art, kurz in funde():
        if kurz in AUSNAHMEN.get(relativ, frozenset()):
            geprueft += 1
            continue
        ungeprueft.append(f"{relativ}:{nummer}: {art} [{kurz}]")
    return ungeprueft, geprueft


def main() -> int:
    ungeprueft, geprueft = scan()
    for fund in ungeprueft:
        print(f"FUND: {fund}")
    print(f"{len(ungeprueft)} ungeprüfte Fund(e), {geprueft} geprüfte Ausnahme(n).")
    return 1 if ungeprueft else 0


if __name__ == "__main__":
    sys.exit(main())
