import json
from unittest.mock import MagicMock, patch

import pytest

from app.core.enums import LanguageIssueType, ParagraphType, RiskLevel
from app.schemas.review import LanguageReviewInput, LanguageReviewResult
from app.services.llm.openai_client import OpenAICompatibleClient


def _make_input(text: str, uid: str = "P000001") -> LanguageReviewInput:
    return LanguageReviewInput(
        paragraph_uid=uid,
        paragraph_type=ParagraphType.BODY,
        current_text=text,
    )


def _make_client() -> OpenAICompatibleClient:
    return OpenAICompatibleClient(
        api_key="sk-test",
        base_url="https://api.test.com/v1",
        model="test-model",
        timeout=30,
        max_retries=1,
    )


def _mock_response(content: str) -> MagicMock:
    """Build a mock OpenAI chat.completions.create response."""
    mock_message = MagicMock()
    mock_message.content = content
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    return mock_response


class TestOpenAICompatibleClientValidJSON:
    def test_parses_valid_json(self):
        client = _make_client()
        payload = {
            "paragraph_uid": "P000001",
            "status": "success",
            "need_revision": True,
            "original_text": "这个东西能够解决该问题。",
            "revised_text": "该方法能够解决该问题。",
            "language_issues": [
                {
                    "issue_type": "colloquial_expression",
                    "original_phrase": "这个东西",
                    "suggested_phrase": "该方法",
                    "reason": "口语化表达。",
                    "severity": "medium",
                }
            ],
            "suggestions": ["建议避免口语化。"],
            "reasons": ["修改后更学术。"],
            "style_score": {"academic_tone": 3, "conciseness": 4, "clarity": 4, "logical_coherence": 4},
            "risk_level": "medium",
        }

        with patch.object(client.client.chat.completions, "create", return_value=_mock_response(json.dumps(payload))) as mock_create:
            result = client.review_language(_make_input("这个东西能够解决该问题。"))

        assert isinstance(result, LanguageReviewResult)
        assert result.status == "success"
        assert result.need_revision is True
        assert len(result.language_issues) == 1
        assert result.language_issues[0].issue_type == LanguageIssueType.COLLOQUIAL_EXPRESSION
        assert result.risk_level == RiskLevel.MEDIUM
        mock_create.assert_called()

    def test_parses_no_revision_json(self):
        client = _make_client()
        payload = {
            "paragraph_uid": "P000001",
            "status": "success",
            "need_revision": False,
            "original_text": "本文提出了一种方法。",
            "risk_level": "low",
        }

        with patch.object(client.client.chat.completions, "create", return_value=_mock_response(json.dumps(payload))):
            result = client.review_language(_make_input("本文提出了一种方法。"))

        assert result.need_revision is False
        assert result.language_issues == []
        assert result.risk_level == RiskLevel.LOW


class TestOpenAICompatibleClientMarkdownJSON:
    def test_parses_json_in_markdown_code_block(self):
        client = _make_client()
        payload = {
            "paragraph_uid": "P000001",
            "status": "success",
            "need_revision": True,
            "original_text": "这个东西能够解决该问题。",
            "revised_text": "该方法能够解决该问题。",
            "language_issues": [],
            "suggestions": [],
            "reasons": [],
            "risk_level": "low",
        }
        wrapped = f'```json\n{json.dumps(payload)}\n```'

        with patch.object(client.client.chat.completions, "create", return_value=_mock_response(wrapped)):
            result = client.review_language(_make_input("这个东西能够解决该问题。"))

        assert result.status == "success"
        assert result.need_revision is True

    def test_parses_json_in_plain_code_block(self):
        client = _make_client()
        payload = {
            "paragraph_uid": "P000001",
            "status": "success",
            "need_revision": False,
            "original_text": "本文提出了一种方法。",
            "risk_level": "low",
        }
        wrapped = f'```\n{json.dumps(payload)}\n```'

        with patch.object(client.client.chat.completions, "create", return_value=_mock_response(wrapped)):
            result = client.review_language(_make_input("本文提出了一种方法。"))

        assert result.status == "success"
        assert result.need_revision is False


class TestOpenAICompatibleClientDefensiveParsing:
    def test_missing_fields_uses_defaults(self):
        client = _make_client()
        # missing style_score, suggestions, reasons, revised_text
        payload = {
            "paragraph_uid": "P000001",
            "status": "success",
            "need_revision": False,
            "original_text": "本文提出了一种方法。",
            "language_issues": [],
            "risk_level": "low",
        }

        with patch.object(client.client.chat.completions, "create", return_value=_mock_response(json.dumps(payload))):
            result = client.review_language(_make_input("本文提出了一种方法。"))

        assert result.status == "success"
        assert result.style_score is None
        assert result.suggestions == []
        assert result.reasons == []
        assert result.revised_text is None

    def test_skips_invalid_language_issues(self):
        client = _make_client()
        payload = {
            "paragraph_uid": "P000001",
            "status": "success",
            "need_revision": True,
            "original_text": "这个东西能够解决该问题。",
            "language_issues": [
                {
                    "issue_type": "colloquial_expression",
                    "original_phrase": "这个东西",
                    "suggested_phrase": "该方法",
                    "reason": "口语化。",
                    "severity": "medium",
                },
                {
                    "issue_type": "invalid_issue_type_xyz",
                    "reason": "非法类型",
                    "severity": "high",
                },
            ],
            "risk_level": "medium",
        }

        with patch.object(client.client.chat.completions, "create", return_value=_mock_response(json.dumps(payload))):
            result = client.review_language(_make_input("这个东西能够解决该问题。"))

        assert len(result.language_issues) == 1
        assert result.language_issues[0].issue_type == LanguageIssueType.COLLOQUIAL_EXPRESSION

    def test_invalid_risk_level_defaults_to_low(self):
        client = _make_client()
        payload = {
            "paragraph_uid": "P000001",
            "status": "success",
            "need_revision": False,
            "original_text": "本文提出了一种方法。",
            "risk_level": "super_high",
        }

        with patch.object(client.client.chat.completions, "create", return_value=_mock_response(json.dumps(payload))):
            result = client.review_language(_make_input("本文提出了一种方法。"))

        assert result.risk_level == RiskLevel.LOW

    def test_missing_original_text_filled_by_validator(self):
        client = _make_client()
        payload = {
            "paragraph_uid": "P000001",
            "status": "success",
            "need_revision": False,
            "risk_level": "low",
        }

        with patch.object(client.client.chat.completions, "create", return_value=_mock_response(json.dumps(payload))):
            result = client.review_language(_make_input("本文提出了一种方法。"))

        assert result.original_text == "本文提出了一种方法。"


class TestOpenAICompatibleClientErrorHandling:
    def test_api_exception_returns_error_result(self):
        client = _make_client()

        with patch.object(client.client.chat.completions, "create", side_effect=RuntimeError("network error")):
            result = client.review_language(_make_input("本文提出了一种方法。"))

        assert result.status == "error"
        assert "network error" in result.error_message
        assert result.risk_level == RiskLevel.LOW

    def test_invalid_json_returns_error_result(self):
        client = _make_client()

        with patch.object(client.client.chat.completions, "create", return_value=_mock_response("not json at all")):
            result = client.review_language(_make_input("本文提出了一种方法。"))

        assert result.status == "error"
        assert result.error_message is not None

    def test_json_root_not_dict_returns_error(self):
        client = _make_client()

        with patch.object(client.client.chat.completions, "create", return_value=_mock_response("[1, 2, 3]")):
            result = client.review_language(_make_input("本文提出了一种方法。"))

        assert result.status == "error"

    def test_response_format_fallback_on_bad_request(self):
        """If first call with response_format raises, fallback to without it."""
        client = _make_client()
        payload = {
            "paragraph_uid": "P000001",
            "status": "success",
            "need_revision": False,
            "original_text": "本文提出了一种方法。",
            "risk_level": "low",
        }

        def side_effect(*args, **kwargs):
            if kwargs.get("response_format"):
                raise RuntimeError("response_format not supported")
            return _mock_response(json.dumps(payload))

        with patch.object(client.client.chat.completions, "create", side_effect=side_effect) as mock_create:
            result = client.review_language(_make_input("本文提出了一种方法。"))

        assert result.status == "success"
        assert mock_create.call_count == 2

    def test_none_content_returns_error(self):
        client = _make_client()
        mock_response = MagicMock()
        mock_choice = MagicMock()
        mock_message = MagicMock()
        mock_message.content = None
        mock_choice.message = mock_message
        mock_response.choices = [mock_choice]

        with patch.object(client.client.chat.completions, "create", return_value=mock_response):
            result = client.review_language(_make_input("本文提出了一种方法。"))

        assert result.status == "error"
        assert "content is None" in result.error_message
