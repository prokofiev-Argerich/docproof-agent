import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    APP_NAME: str = "DocProof Agent"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True

    DATABASE_URL: str = "postgresql://docproof:docproof@localhost:5432/docproof"
    REDIS_URL: str = "redis://localhost:6379/0"

    STORAGE_UPLOADS_DIR: str = str(Path(__file__).resolve().parents[3] / "storage" / "uploads")
    STORAGE_OUTPUTS_DIR: str = str(Path(__file__).resolve().parents[3] / "storage" / "outputs")

    LLM_MOCK_MODE: bool = True


settings = Settings()

os.makedirs(settings.STORAGE_UPLOADS_DIR, exist_ok=True)
os.makedirs(settings.STORAGE_OUTPUTS_DIR, exist_ok=True)
