"""Entschlüsselung der Ereignis-Clips in der Zentrale (ADR-0007).

Das Format entspricht dem Edge-Agenten (edge/sentinel_edge/crypto.py). Ein Test prüft die
Kompatibilität mit einem festen Testvektor. Der Schlüssel dient nur der Prüfansicht.
"""

import base64

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"SNTL"
VERSION = 1
NONCE_BYTES = 12
KEY_BYTES = 32
_HEADER_BYTES = len(MAGIC) + 1 + NONCE_BYTES
_TAG_BYTES = 16


class ClipKeyError(ValueError):
    """Der Clip-Schlüssel ist ungültig. Der Wert wird nie ausgegeben."""


class ClipDecryptionError(ValueError):
    """Der Clip ist verfälscht, gehört zu einem anderen Ereignis oder hat ein falsches Format."""


def parse_key(encoded: str) -> bytes:
    try:
        raw = base64.b64decode(encoded, validate=True)
    except ValueError as exc:
        raise ClipKeyError("Clip-Schlüssel ist kein gültiges Base64") from exc
    if len(raw) != KEY_BYTES:
        raise ClipKeyError(f"Clip-Schlüssel muss {KEY_BYTES} Byte lang sein")
    return raw


def is_envelope(data: bytes) -> bool:
    """Prüft nur Kopf und Länge. Die Entschlüsselung prüft den Inhalt."""
    return (
        len(data) >= _HEADER_BYTES + _TAG_BYTES
        and data.startswith(MAGIC)
        and data[len(MAGIC)] == VERSION
    )


def associated_data(event_id: str, camera_id: str, occurred_at_iso: str) -> bytes:
    return f"{event_id}|{camera_id}|{occurred_at_iso}".encode()


def decrypt(envelope: bytes, key: bytes, aad: bytes) -> bytes:
    if not is_envelope(envelope):
        raise ClipDecryptionError("Unbekanntes Format")
    nonce = envelope[len(MAGIC) + 1 : _HEADER_BYTES]
    try:
        return AESGCM(key).decrypt(nonce, envelope[_HEADER_BYTES:], aad)
    except InvalidTag as exc:
        raise ClipDecryptionError("Prüfung fehlgeschlagen") from exc
