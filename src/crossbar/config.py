"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, loaded from the environment."""

    model_config = SettingsConfigDict(
        env_prefix="CROSSBAR_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    log_level: str = Field(default="INFO")
    debug_log_content: bool = Field(default=False)
    # str | list[str] union so pydantic-settings does not hard-fail on
    # comma-separated values before our validator can split them.
    cors_origins: list[str] | str = Field(default_factory=lambda: ["*"])
    upstream_timeout_seconds: int = Field(default=300, alias="CROSSBAR_UPSTREAM_TIMEOUT")
    probe_cache_ttl_seconds: int = Field(default=60, alias="CROSSBAR_PROBE_CACHE_TTL")
    redis_url: str | None = Field(default=None, alias="REDIS_URL")

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_cors(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value
