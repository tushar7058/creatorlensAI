from typing import Literal, Self

from pydantic import (
    Field,
    PostgresDsn,
    RedisDsn,
    SecretStr,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    render: bool = False
    app_env: Literal["local", "test", "production"] = "local"
    model_mode: Literal["fixture", "live"] = "fixture"
    discovery_limit: int = Field(default=60, ge=1, le=10000)
    require_vectors: bool = False
    admin_api_key: SecretStr | None = Field(default=None, min_length=32, repr=False)
    database_url: PostgresDsn = Field(repr=False)
    redis_url: RedisDsn = Field(repr=False)

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_driver(cls, value: object) -> object:
        if isinstance(value, str) and value.startswith(
            ("postgres://", "postgresql://")
        ):
            return "postgresql+asyncpg://" + value.split("://", 1)[1]
        return value

    @field_validator("database_url")
    @classmethod
    def check_driver(cls, value: PostgresDsn) -> PostgresDsn:
        if value.scheme != "postgresql+asyncpg":
            raise ValueError("Use the asyncpg driver")
        return value

    public_origin: str = Field(default="", pattern=r"^$|^https://[a-z0-9.-]+$")
    google_client_id: str = ""
    google_client_secret: SecretStr | None = None
    mail_api_key: SecretStr | None = None
    mail_from: str = ""
    youtube_api_key: SecretStr | None = Field(default=None, repr=False)
    youtube_daily_detail_limit: int = Field(default=160, ge=0)
    youtube_daily_search_limit: int = Field(default=80, ge=1)
    google_api_key: SecretStr | None = None
    groq_api_key: SecretStr | None = None
    extractor: Literal["gemini", "groq"] = "gemini"
    groq_fallback: bool = False
    gemini_model: str = Field(
        default="", pattern=r"^$|^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$"
    )
    groq_model: str = Field(
        default="", pattern=r"^$|^[A-Za-z0-9][A-Za-z0-9._-]+(/[A-Za-z0-9_-]+)?$"
    )
    embedding_model: str = Field(
        default="", pattern=r"^$|^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$"
    )
    embedding_revision: str = Field(default="", pattern=r"^[a-zA-Z0-9._-]{0,60}$")
    embedding_dimension: int = Field(default=0, ge=0, le=16000)
    google_corpus_sha256: str = Field(default="", pattern=r"^$|^[a-f0-9]{64}$")
    groq_corpus_sha256: str = Field(default="", pattern=r"^$|^[a-f0-9]{64}$")
    allow_query_embedding: bool = False
    service_role: Literal["web", "worker", "dispatcher", "migration"] = "web"

    @model_validator(mode="after")
    def validate_setup(self) -> Self:
        if self.render and self.app_env != "production":
            raise ValueError("Render requires production mode")
        if self.app_env == "production":
            if self.admin_api_key:
                raise ValueError("Demo credentials disabled")
            if self.service_role == "web" and not all(
                [
                    self.public_origin,
                    self.google_client_id,
                    self.google_client_secret,
                    self.mail_api_key,
                    self.mail_from,
                ]
            ):
                raise ValueError("Missing production web configuration")
        if self.model_mode == "live":
            if not all(
                [
                    self.embedding_model,
                    self.embedding_revision,
                    self.embedding_dimension,
                ]
            ):
                raise ValueError("Missing embedding space configuration")
            if self.extractor == "gemini" and not self.gemini_model:
                raise ValueError("Missing Gemini model")
            if self.service_role in ("web", "worker") and not self.google_api_key:
                raise ValueError("Missing Google credentials")
            if (self.extractor == "groq" or self.groq_fallback) and (
                not self.groq_model
                or (self.service_role == "worker" and not self.groq_api_key)
            ):
                raise ValueError("Missing Groq configuration")
        return self
