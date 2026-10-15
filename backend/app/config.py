from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, read from environment variables or a .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./control_plane.db"
    jwt_secret: str = "dev-only-secret-replace-with-32-plus-random-bytes"
    jwt_algorithm: str = "HS256"
    jwt_ttl_minutes: int = 60
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:8080"]

    # "provider:model" string for langchain's init_chat_model, e.g. "anthropic:claude-haiku-5-5".
    # Empty means the agent writes its rationale from a deterministic template (no API key needed).
    llm_model: str = ""

    seed_demo_data: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
