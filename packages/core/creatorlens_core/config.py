from typing import Literal

from pydantic import Field, PostgresDsn, RedisDsn, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    app_env: Literal["local", "test"] = "local"
    model_mode: Literal["fixture"] = "fixture"
    discovery_limit: int = Field(default=60, ge=1, le=10000)
    require_vectors: bool = False
    admin_api_key: SecretStr | None = Field(default=None, min_length=32, repr=False)
    database_url: PostgresDsn = Field(repr=False)
    redis_url: RedisDsn = Field(repr=False)

    @field_validator("database_url")
    @classmethod
    def check_driver(cls, value: PostgresDsn) -> PostgresDsn:
        if value.scheme != "postgresql+asyncpg":
            raise ValueError("Use the asyncpg driver")
        return value
