"""Sendet Ereignisse und verschlüsselte Clips an die Zentrale (ADR-0006).

Fehlermeldungen enthalten weder Token noch vollständige URL.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any

import httpx

from sentinel_edge.outbox import Outbox, OutboxItem

EVENTS_PATH = "/api/v1/edge/events"
CLIP_SUFFIX = "/clip"


@dataclass(frozen=True)
class UploadResult:
    sent: int
    failed: int


class Uploader:
    def __init__(
        self,
        base_url: str,
        device_token: str,
        outbox: Outbox,
        client: httpx.Client | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._outbox = outbox
        self._client = client or httpx.Client(timeout=httpx.Timeout(30.0))
        self._headers = {"Authorization": f"Device {device_token}"}

    def close(self) -> None:
        self._client.close()

    def flush(self, now: float | None = None, limit: int = 20) -> UploadResult:
        sent = 0
        failed = 0
        for item in self._outbox.due(now=now, limit=limit):
            try:
                self._send(item)
            except _UploadError as exc:
                self._outbox.mark_failed(item.id, str(exc), now=now)
                failed += 1
            else:
                self._outbox.mark_sent(item.id)
                if item.clip_path is not None:
                    item.clip_path.unlink(missing_ok=True)
                sent += 1
        return UploadResult(sent=sent, failed=failed)

    def _send(self, item: OutboxItem) -> None:
        # Zuerst das Ereignis (idempotent über die ID), danach der Clip.
        self._post_event(item.payload)
        if item.clip_path is None:
            return
        clip = item.clip_path.read_bytes()
        headers = {
            **self._headers,
            "Content-Type": "application/octet-stream",
            "X-Clip-SHA256": hashlib.sha256(clip).hexdigest(),
        }
        url = f"{self._base_url}{EVENTS_PATH}/{item.event_id}{CLIP_SUFFIX}"
        try:
            clip_response = self._client.put(url, content=clip, headers=headers)
        except httpx.HTTPError as exc:
            raise _UploadError(f"Clip-Upload fehlgeschlagen: {type(exc).__name__}") from exc
        if clip_response.status_code >= 300:
            raise _UploadError(f"Clip abgelehnt: HTTP {clip_response.status_code}")

    def _post_event(self, payload: dict[str, Any]) -> None:
        try:
            response = self._client.post(
                f"{self._base_url}{EVENTS_PATH}", json=payload, headers=self._headers
            )
        except httpx.HTTPError as exc:
            raise _UploadError(f"Verbindung fehlgeschlagen: {type(exc).__name__}") from exc
        if response.status_code >= 300:
            raise _UploadError(f"Ereignis abgelehnt: HTTP {response.status_code}")


class _UploadError(RuntimeError):
    pass
