import logging
import re
import time

from app.core.config import settings
from app.services.llm.logic_base import LogicLLMClient

logger = logging.getLogger(__name__)

# Prefix cleaners for claim lines
_CLAIM_PREFIX_RE = re.compile(r"^\s*(?:[-*•]|\d+[.)、]|\([\d\w]+\)\s*)+\s*")


class OpenAICompatibleLogicClient(LogicLLMClient):
    """OpenAI-compatible client for structural summarization.

    Only section / chapter / document summaries use the real LLM.
    Paragraph summaries are deliberately not implemented here;
    the HybridLogicLLMClient routes them straight to the fallback.
    """

    def __init__(self) -> None:
        from openai import OpenAI

        self.client = OpenAI(
            api_key=settings.LLM_API_KEY,
            base_url=settings.LLM_BASE_URL,
            timeout=settings.LOGIC_LLM_TIMEOUT_SECONDS,
            max_retries=1,
        )
        self.model = settings.LLM_MODEL
        self._rpm = settings.LOGIC_LLM_RATE_LIMIT_RPM
        self._max_tokens = settings.LOGIC_LLM_MAX_TOKENS
        self._req_times: list[float] = []

    # ------------------------------------------------------------------
    # Rate limiter
    # ------------------------------------------------------------------

    def _rate_limit(self) -> None:
        if self._rpm <= 0:
            return

        now = time.monotonic()
        window = 60.0
        self._req_times = [t for t in self._req_times if now - t < window]
        if len(self._req_times) >= self._rpm:
            wait = self._req_times[0] + window - now + 0.05
            if wait > 0:
                time.sleep(wait)
            return self._rate_limit()
        self._req_times.append(now)

    # ------------------------------------------------------------------
    # Generic LLM call
    # ------------------------------------------------------------------

    def _call_llm(self, prompt: str) -> str:
        self._rate_limit()

        logger.info("Calling logic LLM: model=%s", self.model)

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=self._max_tokens,
        )

        content = response.choices[0].message.content
        if content is None or not content.strip():
            raise ValueError("empty logic llm response")

        return content.strip()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _truncate_middle(text: str, max_chars: int) -> str:
        if len(text) <= max_chars:
            return text
        half = max_chars // 2
        return text[:half] + "\n...[truncated]...\n" + text[-half:]

    @staticmethod
    def _join_summaries(summaries: list[str]) -> str:
        return "\n\n".join(f"- {s}" for s in summaries)

    @staticmethod
    def _extract_summary_and_claims(raw: str) -> tuple[str, list[str]]:
        """Parse LLM output looking for Summary / Key Claims sections.

        Returns (summary, claims).  Claims are cleaned and capped at 5.
        If parsing fails, returns (first_non_empty_line, []).
        """
        text = raw.strip()
        if not text:
            return "", []

        lower = text.lower()

        # Find markers (case-insensitive)
        summary_idx = lower.find("summary:")
        claims_idx = lower.find("key claims:")

        summary = ""
        claims: list[str] = []

        if summary_idx != -1 and claims_idx != -1 and claims_idx > summary_idx:
            summary = text[summary_idx + len("summary:") : claims_idx].strip()
            claims_raw = text[claims_idx + len("key claims:") :].strip()
            claims = OpenAICompatibleLogicClient._clean_claims(claims_raw)
        elif summary_idx != -1:
            summary = text[summary_idx + len("summary:") :].strip()
        else:
            # No markers found — take first non-empty line as summary
            for line in text.splitlines():
                stripped = line.strip()
                if stripped:
                    summary = stripped
                    break

        return summary, claims

    @staticmethod
    def _clean_claims(raw: str) -> list[str]:
        results: list[str] = []
        for line in raw.splitlines():
            cleaned = _CLAIM_PREFIX_RE.sub("", line).strip()
            if cleaned:
                results.append(cleaned)
            if len(results) >= 5:
                break
        return results

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def summarize_paragraph(self, text: str, context: str | None = None) -> str:
        raise NotImplementedError(
            "OpenAICompatibleLogicClient does not handle paragraph summaries; "
            "use the fallback/mock client instead."
        )

    def summarize_section(
        self, heading: str, para_summaries: list[str]
    ) -> tuple[str, list[str]]:
        body = self._join_summaries(para_summaries)
        body = self._truncate_middle(body, 2000)

        prompt = (
            f"请为以下学术论文小节生成摘要，并提取关键论点。\n\n"
            f"小节标题：{heading}\n\n"
            f"段落摘要：\n{body}\n\n"
            f"请严格按以下格式输出：\n"
            f"Summary: <一段简洁的摘要，不超过100字>\n"
            f"Key Claims:\n"
            f"- <论点1>\n"
            f"- <论点2>"
        )

        raw = self._call_llm(prompt)
        summary, claims = self._extract_summary_and_claims(raw)
        if not summary:
            raise ValueError("empty summary after parsing")
        return summary, claims

    def summarize_chapter(
        self, heading: str, section_summaries: list[str]
    ) -> tuple[str, list[str]]:
        body = self._join_summaries(section_summaries)
        body = self._truncate_middle(body, 3000)

        prompt = (
            f"请为以下论文章节生成摘要，并提取关键论点。\n\n"
            f"章节标题：{heading}\n\n"
            f"小节摘要：\n{body}\n\n"
            f"请严格按以下格式输出：\n"
            f"Summary: <一段简洁的摘要，不超过150字>\n"
            f"Key Claims:\n"
            f"- <论点1>\n"
            f"- <论点2>"
        )

        raw = self._call_llm(prompt)
        summary, claims = self._extract_summary_and_claims(raw)
        if not summary:
            raise ValueError("empty summary after parsing")
        return summary, claims

    def summarize_document(self, chapter_summaries: list[str]) -> str:
        body = self._join_summaries(chapter_summaries)
        body = self._truncate_middle(body, 4000)

        prompt = (
            f"请为以下学术论文生成全文摘要。\n\n"
            f"各章节摘要：\n{body}\n\n"
            f"请输出一段简洁的全文摘要，不超过200字。"
            f"直接输出摘要文本，不要添加标题或格式标记。"
        )

        raw = self._call_llm(prompt)
        # Document summary is plain text; take first non-empty line
        for line in raw.splitlines():
            stripped = line.strip()
            if stripped:
                return stripped
        raise ValueError("empty document summary after parsing")
