"""Application settings (12-factor: everything comes from the environment)."""

from __future__ import annotations

from functools import lru_cache

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Data Platform API"
    version: str = "1.0.0"
    environment: str = "local"  # local | test | staging | production
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://api:api@localhost:5432/warehouse"
    db_pool_size: int = 10
    db_max_overflow: int = 20

    redis_url: str | None = "redis://localhost:6379/0"
    cache_ttl_seconds: int = 300

    jwt_secret: SecretStr = SecretStr("change-me")
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    bcrypt_rounds: int = 12

    rate_limit_enabled: bool = True
    default_rate_limit: str = "120/minute"
    login_rate_limit: str = "10/minute"

    cors_origins: list[str] = ["http://localhost:3000"]

    @model_validator(mode="after")
    def _no_default_secret_in_prod(self) -> Settings:
        if self.environment in ("staging", "production") and self.jwt_secret.get_secret_value() == "change-me":
            raise ValueError("JWT_SECRET must be set outside local/test environments")
        return self

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
