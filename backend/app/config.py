"""Konfiguration aus Umgebungsvariablen (Präfix SENTINEL_).

Secrets stehen nur in der Umgebung, nie im Code. Datenbank-URLs und Schlüssel werden
nirgends geloggt und nicht in der Repräsentation ausgegeben.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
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
    # Dienstkonto für die Abholung der Anmeldeereignisse (ADR-0010). Rolle view-events.
    keycloak_events_client_id: str = "sentinel-audit"
    keycloak_events_client_secret: SecretStr | None = Field(default=None, repr=False)

    # Browser-Herkünfte, die die API aufrufen dürfen. Keine Platzhalter, keine Credentials.
    cors_allowed_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    # Standard-Löschfristen (Spezifikation: kurz, konfigurierbar).
    retention_non_event_hours: int = Field(default=72, ge=1, le=24 * 30)
    retention_event_days: int = Field(default=30, ge=1, le=365)

    # Clip-Schlüssel (ADR-0007): Base64, 32 Byte. Ohne Schlüssel sind Clip-Routen geschlossen.
    clip_key: SecretStr | None = None

    # S3-kompatibler Objektspeicher (SeaweedFS, ADR-0001). Ohne Endpunkt sind Clips geschlossen.
    s3_endpoint_url: str | None = None
    s3_bucket: str = "sentinel-clips"
    s3_region: str = "us-east-1"
    s3_access_key: SecretStr | None = None
    s3_secret_key: SecretStr | None = None

    # Grenzen für Edge-Uploads und Schutz vor Überlastung (P6).
    edge_clip_max_bytes: int = Field(default=32 * 1024 * 1024, ge=1024, le=256 * 1024 * 1024)
    edge_rate_limit_per_minute: int = Field(default=120, ge=1, le=10_000)
    # Ein Gerät gilt nach so vielen Sekunden ohne Kontakt als nicht verbunden (Kamera-Status).
    edge_offline_after_seconds: int = Field(default=300, ge=60, le=86_400)

    # Vorschau im Browser: FFmpeg-Programm für die Umwandlung in MP4 (nur Kopieren der Ströme).
    # Ohne Angabe ist die Vorschau aus. Die Produktversion braucht einen LGPL-Build (licenses.md).
    ffmpeg_bin: str | None = None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
