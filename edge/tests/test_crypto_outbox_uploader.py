import base64
import hashlib
import json
from pathlib import Path

import httpx
import pytest

from sentinel_edge import crypto
from sentinel_edge.outbox import Outbox
from sentinel_edge.uploader import Uploader

KEY = bytes(range(32))
AAD = crypto.associated_data("evt-1", "cam-1", "2026-12-30T10:00:00+00:00")


def test_encrypt_decrypt_roundtrip_and_envelope_header() -> None:
    envelope = crypto.encrypt(b"clip-bytes", KEY, AAD)
    assert envelope.startswith(crypto.MAGIC)
    assert envelope[4] == crypto.VERSION
    assert b"clip-bytes" not in envelope
    assert crypto.decrypt(envelope, KEY, AAD) == b"clip-bytes"


def test_decrypt_rejects_other_event_tampering_and_wrong_key() -> None:
    envelope = crypto.encrypt(b"clip-bytes", KEY, AAD)
    other_aad = crypto.associated_data("evt-2", "cam-1", "2026-12-30T10:00:00+00:00")
    with pytest.raises(crypto.ClipDecryptionError):
        crypto.decrypt(envelope, KEY, other_aad)
    tampered = envelope[:-1] + bytes([envelope[-1] ^ 1])
    with pytest.raises(crypto.ClipDecryptionError):
        crypto.decrypt(tampered, KEY, AAD)
    with pytest.raises(crypto.ClipDecryptionError):
        crypto.decrypt(envelope, bytes(32), AAD)
    with pytest.raises(crypto.ClipDecryptionError):
        crypto.decrypt(b"nope", KEY, AAD)


def test_parse_key_validates_length_and_encoding() -> None:
    assert crypto.parse_key(crypto.generate_key()) is not None
    with pytest.raises(crypto.ClipKeyError):
        crypto.parse_key(base64.b64encode(b"short").decode())
    with pytest.raises(crypto.ClipKeyError):
        crypto.parse_key("kein base64 !!!")


def test_outbox_enqueue_is_idempotent_and_backoff_grows(tmp_path: Path) -> None:
    outbox = Outbox(tmp_path / "outbox.db")
    outbox.enqueue("evt-1", {"id": "evt-1"}, None)
    outbox.enqueue("evt-1", {"id": "evt-1"}, None)
    assert outbox.pending_count() == 1

    items = outbox.due(now=1e12)
    assert len(items) == 1
    first = outbox.mark_failed(items[0].id, "Verbindung fehlgeschlagen", now=1000.0)
    second = outbox.mark_failed(items[0].id, "Verbindung fehlgeschlagen", now=1000.0)
    assert second > first
    assert outbox.due(now=1000.0) == []
    assert outbox.last_error("evt-1") == "Verbindung fehlgeschlagen"

    outbox.mark_sent(items[0].id)
    assert outbox.pending_count() == 0
    assert outbox.sent_count() == 1
    outbox.close()


def _outbox_with_clip(tmp_path: Path) -> tuple[Outbox, Path]:
    clip_file = tmp_path / "clip.snt"
    clip_file.write_bytes(crypto.encrypt(b"x" * 64, KEY, AAD))
    outbox = Outbox(tmp_path / "outbox.db")
    outbox.enqueue("evt-1", {"id": "evt-1", "hint_type": "auffaellige_bewegung"}, clip_file)
    return outbox, clip_file


def test_uploader_sends_event_then_clip_with_checksum(tmp_path: Path) -> None:
    outbox, clip_file = _outbox_with_clip(tmp_path)
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(201 if request.method == "POST" else 204)

    uploader = Uploader(
        "https://zentrale.test",
        "geheim-token",
        outbox,
        httpx.Client(transport=httpx.MockTransport(handler)),
    )
    result = uploader.flush(now=1e12)

    assert (result.sent, result.failed) == (1, 0)
    assert [c.method for c in calls] == ["POST", "PUT"]
    assert calls[0].headers["Authorization"] == "Device geheim-token"
    body = json.loads(calls[0].content)
    assert body["hint_type"] == "auffaellige_bewegung"
    put = calls[1]
    assert put.url.path == "/api/v1/edge/events/evt-1/clip"
    assert put.headers["X-Clip-SHA256"] == hashlib.sha256(put.content).hexdigest()
    assert not clip_file.exists()
    outbox.close()


def test_uploader_keeps_item_on_failure_and_hides_token(tmp_path: Path) -> None:
    outbox, clip_file = _outbox_with_clip(tmp_path)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    uploader = Uploader(
        "https://zentrale.test",
        "geheim-token",
        outbox,
        httpx.Client(transport=httpx.MockTransport(handler)),
    )
    result = uploader.flush(now=1e12)

    assert (result.sent, result.failed) == (0, 1)
    assert clip_file.exists()
    error = outbox.last_error("evt-1") or ""
    assert "503" in error
    assert "geheim-token" not in error
    outbox.close()


def test_uploader_reports_connection_errors_without_url(tmp_path: Path) -> None:
    outbox, _ = _outbox_with_clip(tmp_path)

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    uploader = Uploader(
        "https://zentrale.test",
        "geheim-token",
        outbox,
        httpx.Client(transport=httpx.MockTransport(handler)),
    )
    result = uploader.flush(now=1e12)
    assert result.failed == 1
    error = outbox.last_error("evt-1") or ""
    assert "zentrale.test" not in error
    assert "ConnectError" in error
    outbox.close()
