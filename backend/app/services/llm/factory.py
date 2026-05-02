import os

from app.services.llm.base import LLMClient
from app.services.llm.mock_client import MockLLMClient


def get_llm_client() -> LLMClient:
    mock_flag = os.environ.get("LLM_MOCK_MODE", "true").lower()
    if mock_flag in ("true", "1", "yes"):
        return MockLLMClient()
    # TODO: 后续实现真实 LLM 客户端后在此分发
    return MockLLMClient()
