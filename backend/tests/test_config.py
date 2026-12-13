import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_settings_reject_placeholder_jwt_secret():
    with pytest.raises(ValidationError):
        Settings(
            database_url="sqlite+pysqlite:///:memory:",
            jwt_secret="REPLACE_WITH_A_RANDOM_SECRET_THAT_IS_LONG_ENOUGH",
        )

    settings = Settings(
        database_url="sqlite+pysqlite:///:memory:",
        jwt_secret="test-only-secret-that-is-long-enough-123456",
    )
    assert settings.jwt_secret.get_secret_value().startswith("test-only")


def test_settings_include_supported_local_web_origins():
    settings = Settings(
        database_url="sqlite+pysqlite:///:memory:",
        jwt_secret="test-only-secret-that-is-long-enough-123456",
        cors_origins=["http://localhost:8080"],
    )

    assert settings.cors_origins == [
        "http://localhost:8080",
        "http://localhost:53511",
        "http://127.0.0.1:53511",
        "http://localhost:5001",
        "http://127.0.0.1:5001",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


def test_cors_origins_are_loaded_from_json_environment(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite+pysqlite:///:memory:")
    monkeypatch.setenv(
        "JWT_SECRET",
        "test-only-secret-that-is-long-enough-123456",
    )
    monkeypatch.setenv("CORS_ORIGINS", '["http://localhost:8080"]')

    settings = Settings(_env_file=None)

    assert "http://localhost:8080" in settings.cors_origins
    assert "http://localhost:53511" in settings.cors_origins
    assert "http://localhost:5173" in settings.cors_origins


def test_ai_worker_token_is_optional_but_must_be_strong_when_configured():
    base = {
        "database_url": "sqlite+pysqlite:///:memory:",
        "jwt_secret": "test-only-secret-that-is-long-enough-123456",
    }

    assert Settings(**base, ai_worker_token="").ai_worker_token is None
    with pytest.raises(ValidationError, match="AI_WORKER_TOKEN"):
        Settings(**base, ai_worker_token="too-short")
    assert (
        Settings(**base, ai_worker_token="w" * 48)
        .ai_worker_token.get_secret_value()
        == "w" * 48
    )
