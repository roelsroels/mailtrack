"""Application settings.

All settings are read from environment variables prefixed with ``SET_``
(e.g. ``SET_DATABASE_URL=sqlite:///./tracker.db``).
"""

from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SET_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "sqlite:///./tracker.db"
    api_key: str | None = None
    prefetch_window_seconds: int = 10
    dedupe_window_seconds: int = 300
    treat_early_human_opens_as_prefetch: bool = False
    excluded_sender_ips: list[str] = []
    excluded_sender_user_agents: list[str] = []
    excluded_sender_fingerprints: list[str] = []
    extra_bot_user_agents: list[str] = []
    geoip_db_path: str | None = None
    trust_proxy_headers: bool = True
    pixel_format: Literal["gif", "png"] = "gif"
    cors_origins: list[str] = []

    @field_validator(
        "excluded_sender_ips",
        "excluded_sender_user_agents",
        "excluded_sender_fingerprints",
        "extra_bot_user_agents",
        "cors_origins",
        mode="before",
    )
    @classmethod
    def _split_csv(cls, v: object) -> object:
        if isinstance(v, str):
            return [s.strip() for s in v.split(",") if s.strip()]
        return v
