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
    LLM_PROVIDER: str = "mock"
    LLM_API_KEY: str | None = None
    LLM_BASE_URL: str | None = None
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TIMEOUT_SECONDS: int = 180
    LLM_MAX_RETRIES: int = 2
    LLM_RATE_LIMIT_RPM: int = 30
    LLM_PARSE_RETRY_ENABLED: bool = True

    # Logic layer LLM (structure summary only)
    LOGIC_LLM_MOCK_MODE: bool = True
    LOGIC_LLM_RATE_LIMIT_RPM: int = 10
    LOGIC_LLM_MAX_CALLS_PER_TASK: int = 20
    LOGIC_LLM_MAX_TOKENS: int = 256
    LOGIC_LLM_TIMEOUT_SECONDS: int = 60


settings = Settings()

os.makedirs(settings.STORAGE_UPLOADS_DIR, exist_ok=True)
os.makedirs(settings.STORAGE_OUTPUTS_DIR, exist_ok=True)
