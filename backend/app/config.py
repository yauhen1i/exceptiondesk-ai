from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ExceptionDesk AI"
    environment: str = "development"
    database_path: str = "data/exceptiondesk.db"
    cors_origins: str = "http://localhost:5173,http://localhost:8080"
    rate_limit_per_minute: int = Field(default=90, ge=10, le=1000)
    max_request_bytes: int = Field(default=1_000_000, ge=10_000, le=10_000_000)

    nebius_api_key: str | None = None
    nebius_base_url: str = "https://api.tokenfactory.nebius.com/v1/"
    nebius_model: str = "Qwen/Qwen3-30B-A3B-fast"

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def database_file(self) -> Path:
        path = Path(self.database_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()
