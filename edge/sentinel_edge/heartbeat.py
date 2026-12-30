"""Meldet der Zentrale regelmäßig, ob das Edge-Gerät läuft (Kamera-Status, ADR-0006).

Fehlermeldungen enthalten weder Token noch vollständige URL.
"""

from __future__ import annotations

import logging

import httpx

HEARTBEAT_PATH = "/api/v1/edge/heartbeat"
HEARTBEAT_SECONDS = 60.0

_LOG = logging.getLogger(__name__)


class Heartbeat:
    def __init__(
        self,
        base_url: str,
        device_token: str,
        client: httpx.Client | None = None,
    ) -> None:
        self._url = base_url.rstrip("/") + HEARTBEAT_PATH
        self._headers = {"Authorization": f"Device {device_token}"}
        self._client = client or httpx.Client(timeout=httpx.Timeout(10.0))

    def close(self) -> None:
        self._client.close()

    def send(self, status: str) -> bool:
        """Sendet den Zustand. Gibt False zurück, wenn die Zentrale ihn nicht angenommen hat."""
        try:
            response = self._client.post(self._url, json={"status": status}, headers=self._headers)
        except httpx.HTTPError:
            _LOG.warning("Heartbeat nicht zugestellt, Zentrale nicht erreichbar.")
            return False
        if response.status_code != 204:
            _LOG.warning("Heartbeat abgelehnt, HTTP %s.", response.status_code)
            return False
        return True
