"""Interoperabilität: Die Zentrale entschlüsselt Clips des Edge-Agenten (ADR-0007).

Der Testvektor wurde mit edge/sentinel_edge/crypto.py erzeugt. Der Schlüssel ist ein Testwert.
"""

import base64

import pytest

from app import clips_crypto

TEST_KEY_B64 = "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8="
ENVELOPE_B64 = (
    "U05UTAEghRJ+PX0OaAl40Hwlv/mfybNIJb5o1R96ifq80ZXMVu2wWSqndjG5C4SXSg8DhJgR1ArGO3bh2qYf4f4QA+D"
    "dmwNi2pbSy62tW+uRTxyOBXA/HnmqQku11tOunaUE5LcYG4Je"
)
AAD = (
    b"5f0c1e2a-9b7d-4c1e-8a22-3f6d1b0e7c11|2a7c4d10-1b2c-4d5e-9f00-112233445566"
    b"|2026-12-30T09:00:03+00:00"
)
PLAIN = b"\x47TESTCLIP" * 8


def test_edge_vector_decrypts_with_matching_associated_data() -> None:
    key = clips_crypto.parse_key(TEST_KEY_B64)
    envelope = base64.b64decode(ENVELOPE_B64)
    assert clips_crypto.is_envelope(envelope)
    assert clips_crypto.decrypt(envelope, key, AAD) == PLAIN


def test_edge_vector_fails_for_other_event_or_camera() -> None:
    key = clips_crypto.parse_key(TEST_KEY_B64)
    envelope = base64.b64decode(ENVELOPE_B64)
    other = clips_crypto.associated_data(
        "00000000-0000-0000-0000-000000000000",
        "2a7c4d10-1b2c-4d5e-9f00-112233445566",
        "2026-12-30T09:00:03+00:00",
    )
    with pytest.raises(clips_crypto.ClipDecryptionError):
        clips_crypto.decrypt(envelope, key, other)


def test_parse_key_rejects_wrong_length_and_encoding() -> None:
    with pytest.raises(clips_crypto.ClipKeyError):
        clips_crypto.parse_key(base64.b64encode(b"zu kurz").decode())
    with pytest.raises(clips_crypto.ClipKeyError):
        clips_crypto.parse_key("kein base64 !!!")


def test_is_envelope_checks_magic_and_version() -> None:
    assert not clips_crypto.is_envelope(b"XXXX" + b"\x01" * 60)
    assert not clips_crypto.is_envelope(b"SNTL\x02" + b"\x00" * 60)
    assert not clips_crypto.is_envelope(b"SNTL\x01")
