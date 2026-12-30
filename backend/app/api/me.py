"""Identität der angemeldeten Person."""

from fastapi import APIRouter
from pydantic import BaseModel

from app.auth.dependencies import CurrentUser

router = APIRouter(prefix="/api/v1", tags=["identität"])


class MeResponse(BaseModel):
    subject: str
    roles: list[str]


@router.get("/me", response_model=MeResponse)
async def read_me(user: CurrentUser) -> MeResponse:
    """Gibt die pseudonyme Subject-ID und die Rollen aus dem Token zurück."""
    return MeResponse(subject=user.subject, roles=sorted(user.roles))
