import os

from app.services.llm.logic_base import LogicLLMClient
from app.services.llm.mock_logic_client import MockLogicLLMClient


def get_logic_llm_client() -> LogicLLMClient:
    mock_flag = os.environ.get("LLM_MOCK_MODE", "true").lower()
    if mock_flag in ("true", "1", "yes"):
        return MockLogicLLMClient()
    return MockLogicLLMClient()
