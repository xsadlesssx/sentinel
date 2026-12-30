"""FastAPI-Abhängigkeiten für geschützte Routen."""

from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.models import AuthenticatedUser
from app.auth.verifier import InvalidTokenError, TokenVerifier

_bearer = HTTPBearer(auto_error=False)
_UNAUTHORIZED_HEADERS = {"WWW-Authenticate": "Bearer"}


def get_token_verifier(request: Request) -> TokenVerifier | None:
    verifier: TokenVerifier | None = getattr(request.app.state, "token_verifier", None)
    return verifier


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> AuthenticatedUser:
    verifier = get_token_verifier(request)
    if credentials is None or verifier is None:
        raise HTTPException(
            status_code=401,
            detail="Anmeldung erforderlich.",
            headers=_UNAUTHORIZED_HEADERS,
        )
    try:
        return verifier.verify(credentials.credentials)
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=401,
            detail="Die Anmeldung ist ungültig oder abgelaufen.",
            headers=_UNAUTHORIZED_HEADERS,
        ) from exc


CurrentUser = Annotated[AuthenticatedUser, Depends(get_current_user)]
