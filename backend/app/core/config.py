from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_CITIZEN_WEB_ORIGINS = (
    "http://localhost:53511",
    "http://127.0.0.1:53511",
    "http://localhost:5001",
    "http://127.0.0.1:5001",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
)
_ADMIN_WEB_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


class Settings(BaseSettings):
    database_url: str
    jwt_secret: SecretStr
    ai_worker_token: SecretStr | None = None
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    cors_origins: list[str] = Field(default_factory=list)
    redis_url: str | None = None
    evidence_storage_path: Path = Path("storage/evidence")
    max_evidence_size_bytes: int = 50 * 1024 * 1024

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("cors_origins")
    @classmethod
    def include_local_web_origins(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys([*value, *_CITIZEN_WEB_ORIGINS, *_ADMIN_WEB_ORIGINS]))

    @field_validator("jwt_secret")
    @classmethod
    def require_non_default_jwt_secret(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if (
            len(secret) < 32
            or secret.lower() in {"changeme", "change_me"}
            or secret.upper().startswith(("REPLACE_", "CHANGE_ME"))
        ):
            raise ValueError("JWT_SECRET must be at least 32 characters")
        return value

    @field_validator("ai_worker_token", mode="before")
    @classmethod
    def normalize_ai_worker_token(cls, value: str | SecretStr | None) -> str | SecretStr | None:
        return None if value == "" else value

    @field_validator("ai_worker_token")
    @classmethod
    def require_secure_ai_worker_token(
        cls, value: SecretStr | None
    ) -> SecretStr | None:
        if value is not None and len(value.get_secret_value()) < 32:
            raise ValueError("AI_WORKER_TOKEN must be at least 32 characters")
        return value

    @field_validator("access_token_expire_minutes")
    @classmethod
    def require_positive_expiration(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("ACCESS_TOKEN_EXPIRE_MINUTES must be positive")
        return value

    @field_validator("max_evidence_size_bytes")
    @classmethod
    def require_positive_upload_limit(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("MAX_EVIDENCE_SIZE_BYTES must be positive")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
