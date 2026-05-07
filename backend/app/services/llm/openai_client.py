import json
import logging
import re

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

# regex to extract JSON from markdown code block
_JSON_CODE_BLOCK_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


class OpenAICompatibleClient(LLMClient):
    def __init__(
        self,
        api_key: str,
        base_url: str | None,
        model: str,
        timeout: int,
        max_retries: int,
    ):
        from openai import OpenAI

        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
        )
        self.model = model

    def review_language(self, input_data: LanguageReviewInput) -> LanguageReviewResult:
        prompt = build_language_review_prompt(input_data)

        try:
            raw_text = self._call_llm(prompt)
            parsed = self._extract_json(raw_text)
            result = self._parse_result(parsed, input_data)
            result = validate_language_review_result(result, input_data)
            return result
        except Exception as exc:
            logger.warning("OpenAI-compatible LLM review failed: %s", exc)
            return LanguageReviewResult(
                paragraph_uid=input_data.paragraph_uid,
                status="error",
                original_text=input_data.current_text,
                risk_level=RiskLevel.LOW,
                error_message=f"LLM API error: {exc}",
            )

    def _call_llm(self, prompt: str) -> str:
        """Call chat.completions.create, with response_format fallback."""
        logger.info("Calling real LLM API: model=%s, base_url=%s", self.model, self.client.base_url)

        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]

        # first attempt: with response_format
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                response_format={"type": "json_object"},
            )
            content = response.choices[0].message.content
            if content is None:
                raise ValueError("LLM response content is None")
            return content
        except Exception as first_exc:
            # fallback: without response_format
            logger.debug(
                "response_format not supported or failed (%s), retrying without it",
                first_exc,
            )
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
            )
            content = response.choices[0].message.content
            if content is None:
                raise ValueError("LLM response content is None")
            return content

    def _extract_json(self, raw_text: str) -> dict:
        """Extract JSON dict from raw text, supporting markdown code blocks."""
        raw_text = raw_text.strip()

        # try direct parse first
        try:
            parsed = json.loads(raw_text)
            if isinstance(parsed, dict):
                return parsed
            raise ValueError(f"JSON root is {type(parsed).__name__}, expected dict")
        except json.JSONDecodeError:
            pass

        # try extract from markdown code block
        match = _JSON_CODE_BLOCK_RE.search(raw_text)
        if match:
            inner = match.group(1).strip()
            try:
                parsed = json.loads(inner)
                if isinstance(parsed, dict):
                    return parsed
                raise ValueError(f"JSON root is {type(parsed).__name__}, expected dict")
            except json.JSONDecodeError as exc:
                raise ValueError(f"Failed to parse JSON from code block: {exc}")

        raise ValueError("Response is not valid JSON")

    def _parse_result(self, parsed: dict, input_data: LanguageReviewInput) -> LanguageReviewResult:
        """Defensively parse dict into LanguageReviewResult."""
        # first attempt: strict Pydantic validation
        try:
            return LanguageReviewResult.model_validate(parsed)
        except Exception:
            logger.debug("Strict LanguageReviewResult validation failed, using defensive parsing")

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

        # parse language_issues defensively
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
                    logger.debug("Skipping language_issue with invalid issue_type: %s", item.get("issue_type"))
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

        # parse suggestions / reasons
        suggestions: list[str] = []
        raw_suggestions = parsed.get("suggestions", [])
        if isinstance(raw_suggestions, list):
            suggestions = [str(s) for s in raw_suggestions if s is not None]

        reasons: list[str] = []
        raw_reasons = parsed.get("reasons", [])
        if isinstance(raw_reasons, list):
            reasons = [str(r) for r in raw_reasons if r is not None]

        # parse style_score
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
