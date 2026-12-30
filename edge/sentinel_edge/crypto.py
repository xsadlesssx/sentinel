"""Clip-Verschlüsselung nach ADR-0007: AES-256-GCM mit Envelope-Format.

Format: MAGIC (4 Byte) | Version (1 Byte) | Nonce (12 Byte) | Ciphertext+Tag.
Die AAD bindet den Clip an Ereignis, Kamera und Startzeit. Ein vertauschter Clip scheitert.
"""

from __future__ import annotations

import base64
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"SNTL"
VERSION = 1
NONCE_BYTES = 12
KEY_BYTES = 32
_HEADER_BYTES = len(MAGIC) + 1 + NONCE_BYTES


class ClipKeyError(ValueError):
    """Der Schlüssel ist ungültig (falsche Länge oder kein Base64)."""


class ClipDecryptionError(ValueError):
    """Der Clip ist verfälscht, gehört zu einem anderen Ereignis oder hat ein falsches Format."""


def parse_key(encoded: str) -> bytes:
    """Liest den Schlüssel aus Base64 (SENTINEL_CLIP_KEY). Der Wert wird nie ausgegeben."""
    try:
        raw = base64.b64decode(encoded, validate=True)
    except ValueError as exc:
        raise ClipKeyError("Schlüssel ist kein gültiges Base64") from exc
    if len(raw) != KEY_BYTES:
        raise ClipKeyError(f"Schlüssel muss {KEY_BYTES} Byte lang sein")
    return raw


def generate_key() -> str:
    """Neuer Schlüssel als Base64. Für Einrichtung und Tests, nie im Repo speichern."""
    return base64.b64encode(os.urandom(KEY_BYTES)).decode("ascii")


def encrypt(plaintext: bytes, key: bytes, associated_data: bytes) -> bytes:
    nonce = os.urandom(NONCE_BYTES)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, associated_data)
    return MAGIC + bytes([VERSION]) + nonce + ciphertext


def decrypt(envelope: bytes, key: bytes, associated_data: bytes) -> bytes:
    if len(envelope) < _HEADER_BYTES + 16 or not envelope.startswith(MAGIC):
        raise ClipDecryptionError("Unbekanntes Format")
    if envelope[len(MAGIC)] != VERSION:
        raise ClipDecryptionError("Unbekannte Version")
    nonce = envelope[len(MAGIC) + 1 : _HEADER_BYTES]
    try:
        return AESGCM(key).decrypt(nonce, envelope[_HEADER_BYTES:], associated_data)
    except InvalidTag as exc:
        raise ClipDecryptionError("Prüfung fehlgeschlagen") from exc


def associated_data(event_id: str, camera_id: str, occurred_at_iso: str) -> bytes:
    return f"{event_id}|{camera_id}|{occurred_at_iso}".encode()
