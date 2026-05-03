import pytest

from app.core.config import settings
from app.services.llm.factory import get_llm_client
from app.services.llm.mock_client import MockLLMClient
from app.services.llm.openai_client import OpenAICompatibleClient


class TestGetLLMClientMockMode:
    def test_mock_mode_returns_mock_client(self, monkeypatch):
        monkeypatch.setattr(settings, "LLM_MOCK_MODE", True)
        monkeypatch.setattr(settings, "LLM_PROVIDER", "openai_compatible")
        monkeypatch.setattr(settings, "LLM_API_KEY", "")
        client = get_llm_client()
        assert isinstance(client, MockLLMClient)

    def test_mock_mode_overrides_provider(self, monkeypatch):
        monkeypatch.setattr(settings, "LLM_MOCK_MODE", True)
        monkeypatch.setattr(settings, "LLM_PROVIDER", "unknown")
        client = get_llm_client()
        assert isinstance(client, MockLLMClient)


class TestGetLLMClientProviderMock:
    def test_provider_mock_returns_mock_client(self, monkeypatch):
        monkeypatch.setattr(settings, "LLM_MOCK_MODE", False)
        monkeypatch.setattr(settings, "LLM_PROVIDER", "mock")
        client = get_llm_client()
        assert isinstance(client, MockLLMClient)


class TestGetLLMClientProviderOpenAICompatible:
    def test_returns_openai_compatible_client(self, monkeypatch):
        monkeypatch.setattr(settings, "LLM_MOCK_MODE", False)
        monkeypatch.setattr(settings, "LLM_PROVIDER", "openai_compatible")
        monkeypatch.setattr(settings, "LLM_API_KEY", "sk-test")
        monkeypatch.setattr(settings, "LLM_BASE_URL", "https://api.test.com/v1")
        monkeypatch.setattr(settings, "LLM_MODEL", "test-model")
        monkeypatch.setattr(settings, "LLM_TIMEOUT_SECONDS", 30)
        monkeypatch.setattr(settings, "LLM_MAX_RETRIES", 1)
        client = get_llm_client()
        assert isinstance(client, OpenAICompatibleClient)
        assert client.model == "test-model"

    def test_missing_api_key_raises_value_error(self, monkeypatch):
        monkeypatch.setattr(settings, "LLM_MOCK_MODE", False)
        monkeypatch.setattr(settings, "LLM_PROVIDER", "openai_compatible")
        monkeypatch.setattr(settings, "LLM_API_KEY", "")
        with pytest.raises(ValueError, match="LLM_API_KEY is required"):
            get_llm_client()

    def test_missing_api_key_none_raises_value_error(self, monkeypatch):
        monkeypatch.setattr(settings, "LLM_MOCK_MODE", False)
        monkeypatch.setattr(settings, "LLM_PROVIDER", "openai_compatible")
        monkeypatch.setattr(settings, "LLM_API_KEY", None)
        with pytest.raises(ValueError, match="LLM_API_KEY is required"):
            get_llm_client()


class TestGetLLMClientUnknownProvider:
    def test_unknown_provider_raises_value_error(self, monkeypatch):
        monkeypatch.setattr(settings, "LLM_MOCK_MODE", False)
        monkeypatch.setattr(settings, "LLM_PROVIDER", "anthropic")
        with pytest.raises(ValueError, match="Unknown LLM provider"):
            get_llm_client()
