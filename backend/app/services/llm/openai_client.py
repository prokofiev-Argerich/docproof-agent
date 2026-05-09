import json
import logging
import re
import time
from dataclasses import dataclass

from app.core.enums import LanguageIssueType, RiskLevel
from app.schemas.review import (
    LanguageIssue,
    LanguageReviewInput,
    LanguageReviewResult,
    StyleScore,
)
from app.services.llm.base import LLMClient
from app.services.prompt_builder import build_language_review_prompt
from app.services.result_validator import validate_language_review_result

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = "你是一位学术论文语言审校专家。请严格按照用户要求输出 JSON，不得添加 markdown 代码块标记或其他额外说明。"

_JSON_CODE_BLOCK_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)
_TRAILING_COMMA_RE = re.compile(r",\s*([}\]])")


@dataclass
class LLMCallResult:
    content: str
    model: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    duration_ms: int = 0
    retry_count: int = 0


class OpenAICompatibleClient(LLMClient):
    def __init__(
        self,
        api_key: str,
        base_url: str | None,
        model: str,
        timeout: int,
        max_retries: int,
        rpm: int = 30,
        parse_retry_enabled: bool = True,
    ):
        from openai import OpenAI

        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
        )
        self.model = model
        self._rpm = rpm
        self._parse_retry_enabled = parse_retry_enabled
        self._req_times: list[float] = []
        self._supports_response_format = True

    # ------------------------------------------------------------------
    # Rate limiter
    # ------------------------------------------------------------------

    def _rate_limit(self) -> None:
        """Per-process sliding-window RPM throttle.

        WARNING: This uses time.monotonic() and only limits requests
        within the current worker process.  It does NOT coordinate across
        multiple Celery workers or machines.  For Beta, keep Celery
        concurrency low (``--concurrency=1`` or ``2``).  For production,
        replace with a Redis-based distributed rate limiter (Phase 11B).
        """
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
    # Public entry point
    # ------------------------------------------------------------------

    def review_language(self, input_data: LanguageReviewInput) -> LanguageReviewResult:
        prompt = build_language_review_prompt(input_data)

        # first attempt
        call_result = self._call_llm(prompt)
        try:
            parsed = self._extract_json(call_result.content)
        except ValueError:
            if self._parse_retry_enabled:
                logger.debug("JSON parse failed, retrying once")
                call_result = self._call_llm(prompt)
                call_result.retry_count += 1
                try:
                    parsed = self._extract_json(call_result.content)
                except ValueError:
                    return self._error_result(
                        input_data, call_result,
                        "LLM JSON parse failed after retry",
                    )
            else:
                return self._error_result(
                    input_data, call_result,
                    "LLM JSON parse failed",
                )

        try:
            result = self._parse_result(parsed, input_data)
        except Exception as exc:
            return self._error_result(
                input_data, call_result,
                f"LLM result parsing failed: {exc}",
            )

        result = validate_language_review_result(result, input_data)

        # attach usage metadata (internal – excluded from serialization)
        result._usage_metadata = {
            "model": call_result.model,
            "prompt_tokens": call_result.prompt_tokens,
            "completion_tokens": call_result.completion_tokens,
            "total_tokens": call_result.total_tokens,
            "duration_ms": call_result.duration_ms,
            "retry_count": call_result.retry_count,
        }

        return result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _call_llm(self, prompt: str) -> LLMCallResult:
        """Call chat.completions.create and return an LLMCallResult.

        HTTP-layer retry is handled by the OpenAI SDK (``max_retries``).
        This method makes exactly *one* logical call (1-3 HTTP attempts
        depending on SDK retry behaviour) and captures token usage.
        """
        self._rate_limit()

        logger.info(
            "Calling real LLM API: model=%s, base_url=%s",
            self.model, self.client.base_url,
        )

        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]

        t0 = time.monotonic()

        # first attempt: with response_format if supported
        try:
            if self._supports_response_format:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    response_format={"type": "json_object"},
                )
            else:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                )
        except Exception as first_exc:
            from openai import BadRequestError

            if isinstance(first_exc, BadRequestError):
                msg = str(first_exc).lower()
                if "response_format" in msg or "json_object" in msg:
                    logger.debug(
                        "response_format not supported (%s), "
                        "disabling for this client",
                        first_exc,
                    )
                    self._supports_response_format = False
                    response = self.client.chat.completions.create(
                        model=self.model,
                        messages=messages,
                    )
                else:
                    raise
            else:
                raise

        duration_ms = int((time.monotonic() - t0) * 1000)

        content = response.choices[0].message.content
        if content is None:
            raise ValueError("LLM response content is None")

        usage = response.usage
        return LLMCallResult(
            content=content,
            model=self.model,
            prompt_tokens=usage.prompt_tokens if usage else 0,
            completion_tokens=usage.completion_tokens if usage else 0,
            total_tokens=usage.total_tokens if usage else 0,
            duration_ms=duration_ms,
        )

    # ------------------------------------------------------------------
    # JSON extraction – safe parse chain
    # ------------------------------------------------------------------

    def _extract_json(self, raw_text: str) -> dict:
        """Extract a JSON dict from *raw_text* using only safe transforms.

        L1 – direct json.loads
        L2 – strip markdown code fence then json.loads
        L3 – extract first ``{`` to last ``}``, strip trailing commas,
             then json.loads

        Raises ValueError if all levels fail.
        Never fabricates missing fields or truncated content.
        """
        raw_text = raw_text.strip()

        # L1 – direct parse
        try:
            parsed = json.loads(raw_text)
            if isinstance(parsed, dict):
                return parsed
            raise ValueError(f"JSON root is {type(parsed).__name__}, expected dict")
        except json.JSONDecodeError:
            pass

        # L2 – markdown code fence
        match = _JSON_CODE_BLOCK_RE.search(raw_text)
        if match:
            inner = match.group(1).strip()
            try:
                parsed = json.loads(inner)
                if isinstance(parsed, dict):
                    return parsed
                raise ValueError(f"JSON root is {type(parsed).__name__}, expected dict")
            except json.JSONDecodeError:
                pass

        # L3 – brace extraction + trailing comma removal
        start = raw_text.find("{")
        end = raw_text.rfind("}")
        if start != -1 and end != -1 and end > start:
            body = raw_text[start:end + 1]
            body = _TRAILING_COMMA_RE.sub(r"\1", body)
            try:
                parsed = json.loads(body)
                if isinstance(parsed, dict):
                    return parsed
                raise ValueError(
                    f"JSON root is {type(parsed).__name__}, expected dict"
                )
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"JSON parse failed after all safe extraction attempts: {exc}"
                )

        raise ValueError("JSON parse failed: no JSON object found in response")

    # ------------------------------------------------------------------
    # Result parsing
    # ------------------------------------------------------------------

    def _parse_result(
        self, parsed: dict, input_data: LanguageReviewInput
    ) -> LanguageReviewResult:
        """Parse *parsed* dict into LanguageReviewResult.

        Tries strict Pydantic validation first, then falls back to
        defensive field-by-field parsing.
        """
        # strict validation
        try:
            return LanguageReviewResult.model_validate(parsed)
        except Exception:
            logger.debug(
                "Strict LanguageReviewResult validation failed, using defensive parsing"
            )

        # defensive parsing
        uid = parsed.get("paragraph_uid") or input_data.paragraph_uid
        status = parsed.get("status", "success")
        need_revision = bool(parsed.get("need_revision", False))
        original_text = parsed.get("original_text") or input_data.current_text
        revised_text = parsed.get("revised_text")
        if revised_text is not None and not isinstance(revised_text, str):
            revised_text = None

        risk_level_str = parsed.get("risk_level", "low")
        try:
            risk_level = RiskLevel(risk_level_str)
        except ValueError:
            risk_level = RiskLevel.LOW

        # language_issues
        language_issues: list[LanguageIssue] = []
        raw_issues = parsed.get("language_issues", [])
        if isinstance(raw_issues, list):
            for item in raw_issues:
                if not isinstance(item, dict):
                    continue
                try:
                    issue_type_str = item.get("issue_type", "colloquial_expression")
                    issue_type = LanguageIssueType(issue_type_str)
                except ValueError:
                    logger.debug(
                        "Skipping language_issue with invalid issue_type: %s",
                        item.get("issue_type"),
                    )
                    continue

                severity_str = item.get("severity", "medium")
                try:
                    severity = RiskLevel(severity_str)
                except ValueError:
                    severity = RiskLevel.MEDIUM

                language_issues.append(
                    LanguageIssue(
                        issue_type=issue_type,
                        original_phrase=item.get("original_phrase"),
                        suggested_phrase=item.get("suggested_phrase"),
                        reason=item.get("reason", ""),
                        severity=severity,
                    )
                )

        # suggestions / reasons
        suggestions: list[str] = []
        raw_suggestions = parsed.get("suggestions", [])
        if isinstance(raw_suggestions, list):
            suggestions = [str(s) for s in raw_suggestions if s is not None]

        reasons: list[str] = []
        raw_reasons = parsed.get("reasons", [])
        if isinstance(raw_reasons, list):
            reasons = [str(r) for r in raw_reasons if r is not None]

        # style_score
        style_score = None
        raw_score = parsed.get("style_score")
        if isinstance(raw_score, dict):
            style_score = StyleScore(
                academic_tone=raw_score.get("academic_tone"),
                conciseness=raw_score.get("conciseness"),
                clarity=raw_score.get("clarity"),
                logical_coherence=raw_score.get("logical_coherence"),
            )

        return LanguageReviewResult(
            paragraph_uid=uid,
            status=status,
            need_revision=need_revision,
            original_text=original_text,
            revised_text=revised_text,
            language_issues=language_issues,
            suggestions=suggestions,
            reasons=reasons,
            style_score=style_score,
            risk_level=risk_level,
        )

    # ------------------------------------------------------------------
    # Error result – never fabricates review content
    # ------------------------------------------------------------------

    def _error_result(
        self,
        input_data: LanguageReviewInput,
        _call_result: LLMCallResult | None,
        message: str,
    ) -> LanguageReviewResult:
        return LanguageReviewResult(
            paragraph_uid=input_data.paragraph_uid,
            status="error",
            need_revision=False,
            original_text=input_data.current_text,
            revised_text=None,
            language_issues=[],
            suggestions=[],
            reasons=[],
            risk_level=RiskLevel.LOW,
            error_message=message,
        )
