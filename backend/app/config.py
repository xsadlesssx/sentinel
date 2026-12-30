"""Konfiguration aus Umgebungsvariablen (Präfix SENTINEL_).

Secrets stehen nur in der Umgebung, nie im Code. Datenbank-URLs enthalten
Passwörter und werden deshalb nirgends geloggt.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SENTINEL_", env_file=".env", extra="ignore")

    environment: Literal["development", "test", "staging", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # Laufzeit-Verbindung: Rolle ohne Owner-Rechte und ohne BYPASSRLS (ADR-0003).
    database_url: str | None = Field(default=None, repr=False)
    # Migrationen laufen mit der Owner-Rolle. Diese URL wird nur von Alembic gelesen.
    migration_database_url: str | None = Field(default=None, repr=False)

    # OIDC: Keycloak-Realm. Ohne Issuer ist keine Anmeldung möglich (fail closed).
    oidc_issuer: str | None = None
    oidc_audience: str = "sentinel-api"
    oidc_jwks_url: str | None = None

    # Browser-Herkünfte, die die API aufrufen dürfen. Keine Platzhalter, keine Credentials.
    cors_allowed_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    # Standard-Löschfristen (Spezifikation: kurz, konfigurierbar).
    retention_non_event_hours: int = Field(default=72, ge=1, le=24 * 30)
    retention_event_days: int = Field(default=30, ge=1, le=365)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
