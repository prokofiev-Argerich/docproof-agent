import logging

from app.core.config import settings
from app.services.llm.logic_base import LogicLLMClient
from app.services.llm.mock_logic_client import MockLogicLLMClient
from app.services.llm.openai_logic_client import OpenAICompatibleLogicClient

logger = logging.getLogger(__name__)


class HybridLogicLLMClient(LogicLLMClient):
    """Routes paragraph summaries to mock, section/chapter/document to real LLM.

    Falls back to mock on any primary failure and enforces a per-task call cap.
    """

    def __init__(
        self,
        primary: LogicLLMClient,
        fallback: LogicLLMClient,
        max_calls: int,
    ) -> None:
        self._primary = primary
        self._fallback = fallback
        self._max_calls = max_calls
        self._call_count = 0

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _try_primary(
        self,
        method_name: str,
        primary_fn,
        fallback_fn,
        input_chars: int,
    ):
        if self._max_calls <= 0 or self._call_count >= self._max_calls:
            return fallback_fn()

        self._call_count += 1
        try:
            return primary_fn()
        except Exception as exc:
            logger.warning(
                "Logic LLM fallback: method=%s error=%s input_chars=%d",
                method_name,
                type(exc).__name__,
                input_chars,
            )
            return fallback_fn()

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def summarize_paragraph(self, text: str, context: str | None = None) -> str:
        # Paragraph summaries never hit the real LLM.
        return self._fallback.summarize_paragraph(text, context)

    def summarize_section(
        self, heading: str, para_summaries: list[str]
    ) -> tuple[str, list[str]]:
        input_chars = len(heading) + sum(len(s) for s in para_summaries)
        return self._try_primary(
            "summarize_section",
            lambda: self._primary.summarize_section(heading, para_summaries),
            lambda: self._fallback.summarize_section(heading, para_summaries),
            input_chars,
        )

    def summarize_chapter(
        self, heading: str, section_summaries: list[str]
    ) -> tuple[str, list[str]]:
        input_chars = len(heading) + sum(len(s) for s in section_summaries)
        return self._try_primary(
            "summarize_chapter",
            lambda: self._primary.summarize_chapter(heading, section_summaries),
            lambda: self._fallback.summarize_chapter(heading, section_summaries),
            input_chars,
        )

    def summarize_document(self, chapter_summaries: list[str]) -> str:
        input_chars = sum(len(s) for s in chapter_summaries)
        return self._try_primary(
            "summarize_document",
            lambda: self._primary.summarize_document(chapter_summaries),
            lambda: self._fallback.summarize_document(chapter_summaries),
            input_chars,
        )


def get_logic_llm_client() -> LogicLLMClient:
    if settings.LOGIC_LLM_MOCK_MODE:
        return MockLogicLLMClient()

    primary = OpenAICompatibleLogicClient()
    fallback = MockLogicLLMClient()
    return HybridLogicLLMClient(
        primary=primary,
        fallback=fallback,
        max_calls=settings.LOGIC_LLM_MAX_CALLS_PER_TASK,
    )
