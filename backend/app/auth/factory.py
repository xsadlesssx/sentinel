"""Baut den Token-Prüfer aus der Konfiguration und lädt die Schlüssel vom Keycloak-JWKS-Endpunkt."""

from typing import Any

import jwt

from app.auth.verifier import TokenVerifier
from app.config import Settings


def build_token_verifier(settings: Settings) -> TokenVerifier | None:
    if not settings.oidc_issuer:
        return None

    issuer = settings.oidc_issuer.rstrip("/")
    jwks_url = settings.oidc_jwks_url or f"{issuer}/protocol/openid-connect/certs"
    client = jwt.PyJWKClient(jwks_url, cache_jwk_set=True, lifespan=300, timeout=5)

    def resolve_key(token: str) -> Any:
        return client.get_signing_key_from_jwt(token).key

    return TokenVerifier(issuer=issuer, audience=settings.oidc_audience, resolve_key=resolve_key)
