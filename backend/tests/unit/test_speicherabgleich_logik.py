"""Auswertung des Speicherabgleichs ohne Datenbank, und die Liste des S3-Speichers."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

from app.datenschutz.speicherabgleich import Verweis, abgleichen
from app.storage import MemoryClipStore, S3ClipStore, StoredObject

NOW = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)
SCHONFRIST = timedelta(hours=24)
OLD = NOW - timedelta(days=3)
FRESH = NOW - timedelta(hours=1)


def test_verwaiste_objekte_nur_nach_ablauf_der_schonfrist() -> None:
    objekte = [
        StoredObject(key="t/alt.snt", modified=OLD),
        StoredObject(key="t/frisch.snt", modified=FRESH),
        StoredObject(key="t/verknuepft.snt", modified=OLD),
    ]
    verweise = [Verweis(key="t/verknuepft.snt", created_at=FRESH)]

    ergebnis = abgleichen(objekte, verweise, NOW, SCHONFRIST)

    assert ergebnis.verwaist == ("t/alt.snt",)
    assert ergebnis.frisch == 1
    assert ergebnis.referenziert == 1
    assert ergebnis.fehlend == ()


def test_verweis_ohne_objekt_gilt_erst_nach_der_schonfrist_als_fehlend() -> None:
    verweise = [
        Verweis(key="t/alt-fehlt.snt", created_at=OLD),
        Verweis(key="t/neu-fehlt.snt", created_at=FRESH),
    ]

    ergebnis = abgleichen([], verweise, NOW, SCHONFRIST)

    assert ergebnis.fehlend == ("t/alt-fehlt.snt",)
    assert ergebnis.verwaist == ()


def test_ohne_schonfrist_wird_jedes_unverknuepfte_objekt_verwaist() -> None:
    objekte = [StoredObject(key="t/a.snt", modified=FRESH)]

    ergebnis = abgleichen(objekte, [], NOW, timedelta(seconds=0))

    assert ergebnis.verwaist == ("t/a.snt",)
    assert ergebnis.frisch == 0


def test_memory_store_listet_schluessel_mit_zeitpunkt() -> None:
    store = MemoryClipStore()
    asyncio.run(store.put("t/b.snt", b"x"))
    asyncio.run(store.put("t/a.snt", b"y"))

    objekte = asyncio.run(store.list_objects())

    assert [o.key for o in objekte] == ["t/a.snt", "t/b.snt"]
    assert all(o.modified.tzinfo is not None for o in objekte)


class _FakePaginator:
    def __init__(self, pages: list[dict[str, Any]]) -> None:
        self._pages = pages

    def paginate(self, **_kwargs: Any) -> list[dict[str, Any]]:
        return self._pages


class _FakeS3:
    def __init__(self, pages: list[dict[str, Any]]) -> None:
        self._pages = pages

    def get_paginator(self, name: str) -> _FakePaginator:
        assert name == "list_objects_v2"
        return _FakePaginator(self._pages)


def test_s3_store_liest_alle_seiten() -> None:
    seiten = [
        {"Contents": [{"Key": "t/1.snt", "LastModified": OLD}]},
        {},  # leere Seite ohne Inhalt
        {"Contents": [{"Key": "t/2.snt", "LastModified": FRESH}]},
    ]
    store = S3ClipStore(_FakeS3(seiten), "sentinel-clips")

    objekte = asyncio.run(store.list_objects())

    assert [(o.key, o.modified) for o in objekte] == [("t/1.snt", OLD), ("t/2.snt", FRESH)]
