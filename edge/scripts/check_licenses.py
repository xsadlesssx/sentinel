"""Lizenzprüfung für die Edge-Umgebung ohne zusätzlichen Download.

Liest die Metadaten der installierten Pakete. Fehlschlag bei GPL-, AGPL-, LGPL-, SSPL- oder
BUSL-Lizenzen und bei fehlender Lizenzangabe. MPL-2.0 wird als Warnung gemeldet, bis das
Projekt darüber entschieden hat (siehe docs/licenses.md).

Aufruf im Verzeichnis edge/: uv run python scripts/check_licenses.py
"""

from __future__ import annotations

import importlib.metadata as metadata
import sys

PROJEKT = "sentinel-edge"
VERBOTEN = ("gpl", "sspl", "busl", "server side public", "business source")
WARNUNG = ("mozilla public license", "mpl-2.0", "mpl 2.0")


def _lizenz(dist: metadata.Distribution) -> str:
    expression = dist.metadata.get("License-Expression") or ""
    if expression.strip():
        return expression.strip()
    lizenz = (dist.metadata.get("License") or "").strip()
    if lizenz and lizenz.upper() != "UNKNOWN" and len(lizenz) < 120:
        return lizenz
    klassifikatoren = [
        c.split("::")[-1].strip()
        for c in (dist.metadata.get_all("Classifier") or [])
        if c.startswith("License ::")
    ]
    return "; ".join(klassifikatoren)


def main() -> int:
    fehler: list[str] = []
    warnungen: list[str] = []
    geprueft = 0
    for dist in metadata.distributions():
        name = dist.metadata.get("Name") or "?"
        if name.lower() == PROJEKT:
            continue
        geprueft += 1
        lizenz = _lizenz(dist)
        zeile = f"{name} {dist.version}: {lizenz or 'KEINE ANGABE'}"
        lower = lizenz.lower()
        if not lizenz or any(wort in lower for wort in VERBOTEN):
            fehler.append(zeile)
        elif any(wort in lower for wort in WARNUNG):
            warnungen.append(zeile)
    for zeile in warnungen:
        print(f"WARNUNG (Entscheidung offen): {zeile}")
    for zeile in fehler:
        print(f"FEHLER: {zeile}")
    print(f"{geprueft} Pakete geprüft, {len(fehler)} Fehler, {len(warnungen)} Warnungen.")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
