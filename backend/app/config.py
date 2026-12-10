"""Application settings loaded from environment / .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_ROOT.parent
DEFAULT_DB_PATH = BACKEND_ROOT / "omnibook.db"


class Settings(BaseSettings):
    """Runtime configuration for OmniBook AI backend."""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: str = ""
    image_api_key: str = ""
    use_mock_ai: bool = True
    database_url: str = f"sqlite+aiosqlite:///{DEFAULT_DB_PATH}"
    rate_limit_interval_sec: float = 3.0
    public_books_dir: str = str(PROJECT_ROOT / "public" / "books")
    cors_origins: str = ""  # comma-separated; see app.main._cors_origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
