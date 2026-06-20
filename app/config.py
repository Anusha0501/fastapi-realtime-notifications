from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    redis_channel: str = Field(default="notifications", alias="REDIS_CHANNEL")
    app_name: str = "FastAPI Real-Time Notifications"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
