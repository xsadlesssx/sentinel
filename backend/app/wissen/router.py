"""Endpunkt für den Wissenskatalog. Jedes Mitglied des Mandanten darf ihn lesen."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from app.tenancy import ALLE_ROLLEN, Actor, actor_with_roles
from app.wissen.katalog import KATALOG_VERSION, RECHTSREGELN, TYPEN

router = APIRouter(prefix="/api/v1", tags=["wissen"])


class HinweisTypOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    schluessel: str
    bezeichnung: str
    beschreibung: str
    bedeutet_nicht: list[str]
    pruefhinweise: list[str]


class KatalogOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    version: str
    regeln: list[str]
    typen: list[HinweisTypOut]


ActorAlle = Annotated[Actor, Depends(actor_with_roles(ALLE_ROLLEN))]


@router.get("/wissenskatalog", response_model=KatalogOut)
async def wissenskatalog(_actor: ActorAlle) -> KatalogOut:
    return KatalogOut(
        version=KATALOG_VERSION,
        regeln=list(RECHTSREGELN),
        typen=[
            HinweisTypOut(
                schluessel=typ.schluessel,
                bezeichnung=typ.bezeichnung,
                beschreibung=typ.beschreibung,
                bedeutet_nicht=list(typ.bedeutet_nicht),
                pruefhinweise=list(typ.pruefhinweise),
            )
            for typ in TYPEN
        ],
    )
