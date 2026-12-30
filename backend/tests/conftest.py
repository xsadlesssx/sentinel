"""Gemeinsame Testfixtures.

Jeder Test startet mit einer leeren SENTINEL_-Umgebung, damit lokale .env-Dateien
oder Shell-Variablen die Ergebnisse nicht verfälschen.
"""

import os
from collections.abc import Iterator

import pytest

from app.config import get_settings


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for key in list(os.environ):
        if key.startswith("SENTINEL_") and not key.startswith("SENTINEL_TEST_"):
            monkeypatch.delenv(key, raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
