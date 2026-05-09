from app.core.config import settings
from app.services.llm.base import LLMClient
from app.services.llm.mock_client import MockLLMClient
from app.services.llm.openai_client import OpenAICompatibleClient


def get_llm_client() -> LLMClient:
    if settings.LLM_MOCK_MODE:
        return MockLLMClient()

    if settings.LLM_PROVIDER == "mock":
        return MockLLMClient()

    if settings.LLM_PROVIDER == "openai_compatible":
        if not settings.LLM_API_KEY:
            raise ValueError(
                "LLM_API_KEY is required when LLM_MOCK_MODE=false and "
                f"LLM_PROVIDER={settings.LLM_PROVIDER!r}. "
                "Please set LLM_API_KEY in your environment or .env file."
            )
        return OpenAICompatibleClient(
            api_key=settings.LLM_API_KEY,
            base_url=settings.LLM_BASE_URL,
            model=settings.LLM_MODEL,
            timeout=settings.LLM_TIMEOUT_SECONDS,
            max_retries=settings.LLM_MAX_RETRIES,
            rpm=settings.LLM_RATE_LIMIT_RPM,
            parse_retry_enabled=settings.LLM_PARSE_RETRY_ENABLED,
        )

    raise ValueError(f"Unknown LLM provider: {settings.LLM_PROVIDER!r}")
