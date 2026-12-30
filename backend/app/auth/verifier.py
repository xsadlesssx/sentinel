"""Prüfung von OIDC-Access-Tokens (JWT, RS256).

Sicherheitsregeln:
- Nur RS256. `none` und HS256 (Verwechslung mit dem öffentlichen Schlüssel) werden abgelehnt.
- Issuer, Audience, exp, iat und sub sind Pflicht.
- Rollen kommen aus `realm_access.roles` und werden auf bekannte Rollen begrenzt.
- Jeder Fehler führt zu InvalidTokenError. Die Fehlerursache wird dem Client nicht mitgeteilt.
"""

from collections.abc import Callable
from typing import Any

import jwt

from app.auth.models import KNOWN_ROLES, AuthenticatedUser

ALGORITHMS = ["RS256"]
LEEWAY_SECONDS = 30
REQUIRED_CLAIMS = ["exp", "iat", "iss", "aud", "sub"]

KeyResolver = Callable[[str], Any]


class InvalidTokenError(Exception):
    """Token ist ungültig, abgelaufen oder stammt nicht von diesem Realm."""


class TokenVerifier:
    def __init__(self, *, issuer: str, audience: str, resolve_key: KeyResolver) -> None:
        self._issuer = issuer
        self._audience = audience
        self._resolve_key = resolve_key

    def verify(self, token: str) -> AuthenticatedUser:
        try:
            key = self._resolve_key(token)
            claims = jwt.decode(
                token,
                key,
                algorithms=ALGORITHMS,
                audience=self._audience,
                issuer=self._issuer,
                leeway=LEEWAY_SECONDS,
                options={"require": REQUIRED_CLAIMS},
            )
        except (jwt.PyJWTError, OSError) as exc:
            raise InvalidTokenError from exc

        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject:
            raise InvalidTokenError

        realm_access = claims.get("realm_access")
        raw_roles: list[Any] = []
        if isinstance(realm_access, dict):
            candidate = realm_access.get("roles", [])
            if isinstance(candidate, list):
                raw_roles = candidate

        roles = frozenset(
            role for role in raw_roles if isinstance(role, str) and role in KNOWN_ROLES
        )
        return AuthenticatedUser(subject=subject, roles=roles)
