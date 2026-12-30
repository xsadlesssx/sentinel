"""Tests für die Token-Prüfung. Keine Netzwerkzugriffe: Schlüssel werden lokal erzeugt."""

import base64
import hashlib
import hmac
import json
import time
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app.auth.verifier import InvalidTokenError, TokenVerifier
from app.main import create_app

ISSUER = "https://auth.example.test/realms/sentinel"
AUDIENCE = "sentinel-api"


@pytest.fixture(scope="module")
def private_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(scope="module")
def other_private_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _claims(
    *,
    sub: str | None = "user-123",
    issuer: str = ISSUER,
    audience: str = AUDIENCE,
    roles: tuple[str, ...] = ("admin",),
    expires_in: int = 300,
) -> dict[str, Any]:
    now = int(time.time())
    claims: dict[str, Any] = {
        "iss": issuer,
        "aud": audience,
        "iat": now,
        "exp": now + expires_in,
        "realm_access": {"roles": list(roles)},
    }
    if sub is not None:
        claims["sub"] = sub
    return claims


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _token(private_key: rsa.RSAPrivateKey, **kwargs: Any) -> str:
    return jwt.encode(_claims(**kwargs), private_key, algorithm="RS256")


def _verifier(private_key: rsa.RSAPrivateKey) -> TokenVerifier:
    public_key = private_key.public_key()
    return TokenVerifier(issuer=ISSUER, audience=AUDIENCE, resolve_key=lambda _token: public_key)


def test_valid_token_yields_subject_and_known_roles(private_key: rsa.RSAPrivateKey) -> None:
    user = _verifier(private_key).verify(_token(private_key, roles=("admin", "unbekannt")))

    assert user.subject == "user-123"
    assert user.roles == frozenset({"admin"})


def test_wrong_audience_is_rejected(private_key: rsa.RSAPrivateKey) -> None:
    token = _token(private_key, audience="anderer-dienst")

    with pytest.raises(InvalidTokenError):
        _verifier(private_key).verify(token)


def test_wrong_issuer_is_rejected(private_key: rsa.RSAPrivateKey) -> None:
    token = _token(private_key, issuer="https://evil.example.test/realms/sentinel")

    with pytest.raises(InvalidTokenError):
        _verifier(private_key).verify(token)


def test_expired_token_is_rejected(private_key: rsa.RSAPrivateKey) -> None:
    token = _token(private_key, expires_in=-120)

    with pytest.raises(InvalidTokenError):
        _verifier(private_key).verify(token)


def test_token_signed_by_other_key_is_rejected(
    private_key: rsa.RSAPrivateKey, other_private_key: rsa.RSAPrivateKey
) -> None:
    token = _token(other_private_key)

    with pytest.raises(InvalidTokenError):
        _verifier(private_key).verify(token)


def test_unsigned_token_is_rejected(private_key: rsa.RSAPrivateKey) -> None:
    token = jwt.encode(_claims(), None, algorithm="none")

    with pytest.raises(InvalidTokenError):
        _verifier(private_key).verify(token)


def test_hs256_token_with_public_key_as_secret_is_rejected(
    private_key: rsa.RSAPrivateKey,
) -> None:
    # Angriff: Algorithmus-Verwechslung. Der öffentliche Schlüssel dient als HMAC-Geheimnis.
    # PyJWT verweigert das Signieren, deshalb wird der Token hier von Hand erzeugt.
    public_pem = private_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64url(json.dumps(_claims()).encode())
    signature = hmac.new(public_pem, f"{header}.{payload}".encode(), hashlib.sha256).digest()
    token = f"{header}.{payload}.{_b64url(signature)}"

    with pytest.raises(InvalidTokenError):
        _verifier(private_key).verify(token)


def test_token_without_subject_is_rejected(private_key: rsa.RSAPrivateKey) -> None:
    token = _token(private_key, sub=None)

    with pytest.raises(InvalidTokenError):
        _verifier(private_key).verify(token)


def test_me_endpoint_requires_token(private_key: rsa.RSAPrivateKey) -> None:
    with TestClient(create_app(token_verifier=_verifier(private_key))) as client:
        response = client.get("/api/v1/me")

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.headers["content-type"].startswith("application/problem+json")


def test_me_endpoint_returns_subject_and_roles(private_key: rsa.RSAPrivateKey) -> None:
    token = _token(private_key, roles=("owner", "auditor"))

    with TestClient(create_app(token_verifier=_verifier(private_key))) as client:
        response = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json() == {"subject": "user-123", "roles": ["auditor", "owner"]}


def test_me_endpoint_rejects_token_from_other_key(
    private_key: rsa.RSAPrivateKey, other_private_key: rsa.RSAPrivateKey
) -> None:
    token = _token(other_private_key)

    with TestClient(create_app(token_verifier=_verifier(private_key))) as client:
        response = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert "signature" not in response.text.lower()


def test_cors_preflight_allows_configured_origin_only(private_key: rsa.RSAPrivateKey) -> None:
    with TestClient(create_app(token_verifier=_verifier(private_key))) as client:
        allowed = client.options(
            "/api/v1/me",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization",
            },
        )
        denied = client.options(
            "/api/v1/me",
            headers={
                "Origin": "https://evil.example.test",
                "Access-Control-Request-Method": "GET",
            },
        )

    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "access-control-allow-credentials" not in allowed.headers
    assert "access-control-allow-origin" not in denied.headers


def test_me_endpoint_is_closed_without_issuer(private_key: rsa.RSAPrivateKey) -> None:
    token = _token(private_key)

    with TestClient(create_app()) as client:  # kein SENTINEL_OIDC_ISSUER gesetzt
        response = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
