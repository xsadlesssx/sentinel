"""Heartbeat gegen einen Testtransport. Es wird keine Verbindung nach außen geöffnet."""

from __future__ import annotations

import json
import logging

import httpx
import pytest

from sentinel_edge.heartbeat import Heartbeat


def _client(handler: httpx.MockTransport | object) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))  # type: ignore[arg-type]


def test_sendet_zustand_mit_geraeteanmeldung() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(204)

    heartbeat = Heartbeat("https://zentrale.test/", "tok-abc", client=_client(handler))
    assert heartbeat.send("laeuft") is True
    assert seen == {
        "url": "https://zentrale.test/api/v1/edge/heartbeat",
        "auth": "Device tok-abc",
        "body": {"status": "laeuft"},
    }


def test_abgelehnt_liefert_false(caplog: pytest.LogCaptureFixture) -> None:
    heartbeat = Heartbeat(
        "https://zentrale.test",
        "geheimer-token-xyz",
        client=_client(lambda _request: httpx.Response(401)),
    )
    with caplog.at_level(logging.WARNING):
        assert heartbeat.send("stoerung") is False
    assert "HTTP 401" in caplog.text
    assert "geheimer-token-xyz" not in caplog.text


def test_nicht_erreichbar_liefert_false_ohne_token_im_log(caplog: pytest.LogCaptureFixture) -> None:
    def unreachable(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("verbindung abgelehnt", request=request)

    heartbeat = Heartbeat(
        "https://zentrale.test", "geheimer-token-xyz", client=_client(unreachable)
    )
    with caplog.at_level(logging.WARNING):
        assert heartbeat.send("laeuft") is False
    assert "nicht erreichbar" in caplog.text
    assert "geheimer-token-xyz" not in caplog.text
