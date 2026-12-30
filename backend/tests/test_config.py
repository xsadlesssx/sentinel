from app.config import Settings


def test_defaults_are_conservative() -> None:
    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.environment == "development"
    assert settings.database_url is None
    assert settings.retention_non_event_hours == 72
    assert settings.retention_event_days == 30


def test_environment_variables_override_defaults(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("SENTINEL_ENVIRONMENT", "staging")
    monkeypatch.setenv("SENTINEL_RETENTION_EVENT_DAYS", "14")

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.environment == "staging"
    assert settings.retention_event_days == 14


def test_database_url_is_not_shown_in_repr(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("SENTINEL_DATABASE_URL", "postgresql+asyncpg://user:geheim@host/db")

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert "geheim" not in repr(settings)
