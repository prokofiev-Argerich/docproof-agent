import pytest

from app.schemas.document import ParsedParagraph
from app.schemas.review import (
    LanguageIssue,
    LanguageReviewInput,
    LanguageReviewResult,
    StyleScore,
)
from app.core.enums import (
    LanguageIssueType,
    ParagraphType,
    ReviewStrength,
    RiskLevel,
)
from app.services.llm.mock_client import MockLLMClient
from app.services.language_review_engine import run_language_review
from app.services.result_validator import validate_language_review_result
from app.services.prompt_builder import build_language_review_prompt


def _make_input(text: str, uid: str = "P000001") -> LanguageReviewInput:
    return LanguageReviewInput(
        paragraph_uid=uid,
        paragraph_type=ParagraphType.BODY,
        current_text=text,
    )


def _make_para(
    index: int = 0,
    text: str = "",
    paragraph_type: ParagraphType = ParagraphType.BODY,
    should_process: bool = False,
    skip_reason: str | None = None,
) -> ParsedParagraph:
    return ParsedParagraph(
        uid=f"P{index + 1:06d}",
        index=index,
        text=text,
        raw_xml="<w:p/>",
        paragraph_type=paragraph_type,
        should_process=should_process,
        skip_reason=skip_reason,
    )


class TestMockClientHit:
    def test_hit_colloquial_zhege_dongxi(self):
        client = MockLLMClient()
        result = client.review_language(_make_input("这个东西能够解决该问题。"))
        assert result.need_revision is True
        assert result.status == "success"
        assert len(result.language_issues) >= 1
        types = [i.issue_type for i in result.language_issues]
        assert LanguageIssueType.COLLOQUIAL_EXPRESSION in types

    def test_hit_colloquial_gao_qingchu(self):
        client = MockLLMClient()
        result = client.review_language(_make_input("需要搞清楚这个问题的本质。"))
        assert result.need_revision is True
        types = [i.issue_type for i in result.language_issues]
        assert LanguageIssueType.COLLOQUIAL_EXPRESSION in types

    def test_hit_non_academic_tone(self):
        client = MockLLMClient()
        result = client.review_language(_make_input("该方法的效果非常好。"))
        assert result.need_revision is True
        types = [i.issue_type for i in result.language_issues]
        assert LanguageIssueType.NON_ACADEMIC_TONE in types

    def test_hit_overstatement_wanquan(self):
        client = MockLLMClient()
        result = client.review_language(_make_input("该方案能够完全解决该问题。"))
        assert result.need_revision is True
        assert result.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL)
        types = [i.issue_type for i in result.language_issues]
        assert LanguageIssueType.OVERSTATEMENT in types

    def test_hit_overstatement_xianzhutisheng(self):
        client = MockLLMClient()
        result = client.review_language(_make_input("实验结果显著提升了性能。"))
        assert result.need_revision is True
        assert result.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL)
        types = [i.issue_type for i in result.language_issues]
        assert LanguageIssueType.OVERSTATEMENT in types

    def test_hit_wordiness(self):
        client = MockLLMClient()
        result = client.review_language(_make_input("该领域存在很多很多问题。"))
        assert result.need_revision is True
        types = [i.issue_type for i in result.language_issues]
        assert LanguageIssueType.WORDINESS in types

    def test_hit_multiple_keywords(self):
        client = MockLLMClient()
        result = client.review_language(_make_input("这个东西能够完全解决该问题。"))
        assert result.need_revision is True
        assert len(result.language_issues) >= 2
        types = {i.issue_type for i in result.language_issues}
        assert LanguageIssueType.COLLOQUIAL_EXPRESSION in types
        assert LanguageIssueType.OVERSTATEMENT in types

    def test_hit_has_revised_text(self):
        client = MockLLMClient()
        result = client.review_language(_make_input("这个东西能够解决该问题。"))
        assert result.revised_text is not None
        assert "这个东西" not in result.revised_text

    def test_hit_has_suggestions_and_reasons(self):
        client = MockLLMClient()
        result = client.review_language(_make_input("这个东西能够解决该问题。"))
        assert len(result.suggestions) >= 1
        assert len(result.reasons) >= 1

    def test_hit_has_style_score(self):
        client = MockLLMClient()
        result = client.review_language(_make_input("完全解决了该问题。"))
        assert result.style_score is not None
        assert result.style_score.academic_tone is not None


class TestMockClientNoHit:
    def test_clean_text_no_revision(self):
        client = MockLLMClient()
        result = client.review_language(_make_input("本文提出了一种基于深度学习的文本分类方法。"))
        assert result.need_revision is False
        assert result.status == "success"
        assert result.revised_text is None
        assert result.language_issues == []
        assert result.suggestions == []
        assert result.reasons == []
        assert result.risk_level == RiskLevel.LOW


class TestRunLanguageReview:
    def test_only_processes_body_should_process(self):
        paras = [
            _make_para(0, "这个东西能够解决问题。", ParagraphType.BODY, True),
            _make_para(1, "本文方法有效。", ParagraphType.BODY, True),
        ]
        results = run_language_review(paras)
        assert len(results) == 2

    def test_skips_formula(self):
        paras = [
            _make_para(0, "x = y + z", ParagraphType.FORMULA, False, "contains_formula"),
        ]
        results = run_language_review(paras)
        assert len(results) == 0

    def test_skips_reference(self):
        paras = [
            _make_para(0, "[1] Smith J. 2020.", ParagraphType.REFERENCE, False, "reference"),
        ]
        results = run_language_review(paras)
        assert len(results) == 0

    def test_skips_code(self):
        paras = [
            _make_para(0, "def foo(): pass", ParagraphType.CODE, False, "code_or_symbol_dense"),
        ]
        results = run_language_review(paras)
        assert len(results) == 0

    def test_skips_heading(self):
        paras = [
            _make_para(0, "第一章 绪论", ParagraphType.HEADING, False, "heading"),
        ]
        results = run_language_review(paras)
        assert len(results) == 0

    def test_skips_empty(self):
        paras = [
            _make_para(0, "", ParagraphType.EMPTY, False, "empty"),
        ]
        results = run_language_review(paras)
        assert len(results) == 0

    def test_skips_figure_caption(self):
        paras = [
            _make_para(0, "图 1 系统架构", ParagraphType.FIGURE_CAPTION, False, "figure_caption"),
        ]
        results = run_language_review(paras)
        assert len(results) == 0

    def test_skips_table_caption(self):
        paras = [
            _make_para(0, "表 1 实验结果", ParagraphType.TABLE_CAPTION, False, "table_caption"),
        ]
        results = run_language_review(paras)
        assert len(results) == 0

    def test_skips_unknown(self):
        paras = [
            _make_para(0, "???", ParagraphType.UNKNOWN, False, "unknown"),
        ]
        results = run_language_review(paras)
        assert len(results) == 0

    def test_skips_body_not_should_process(self):
        paras = [
            _make_para(0, "这个东西能够解决问题。", ParagraphType.BODY, False),
        ]
        results = run_language_review(paras)
        assert len(results) == 0

    def test_mixed_paragraphs(self):
        paras = [
            _make_para(0, "第一章 绪论", ParagraphType.HEADING, False, "heading"),
            _make_para(1, "这个东西能够解决问题。", ParagraphType.BODY, True),
            _make_para(2, "x = y + z", ParagraphType.FORMULA, False, "contains_formula"),
            _make_para(3, "本文方法有效。", ParagraphType.BODY, True),
            _make_para(4, "[1] Smith 2020.", ParagraphType.REFERENCE, False, "reference"),
        ]
        results = run_language_review(paras)
        assert len(results) == 2
        assert results[0].paragraph_uid == "P000002"
        assert results[1].paragraph_uid == "P000004"


class TestResultValidator:
    def test_fixes_empty_original_text(self):
        input_data = _make_input("这是原文。")
        result = LanguageReviewResult(
            paragraph_uid="P000001",
            status="success",
            original_text="",
            risk_level=RiskLevel.LOW,
        )
        fixed = validate_language_review_result(result, input_data)
        assert fixed.original_text == "这是原文。"

    def test_fixes_mismatched_uid(self):
        input_data = _make_input("这是原文。", uid="P000001")
        result = LanguageReviewResult(
            paragraph_uid="P999999",
            status="success",
            original_text="这是原文。",
            risk_level=RiskLevel.LOW,
        )
        fixed = validate_language_review_result(result, input_data)
        assert fixed.paragraph_uid == "P000001"

    def test_need_revision_true_empty_revised_text(self):
        input_data = _make_input("这是原文。")
        result = LanguageReviewResult(
            paragraph_uid="P000001",
            status="success",
            need_revision=True,
            original_text="这是原文。",
            revised_text=None,
            risk_level=RiskLevel.LOW,
        )
        fixed = validate_language_review_result(result, input_data)
        assert fixed.revised_text == "这是原文。"
        assert fixed.error_message is not None
        assert "revised_text" in fixed.error_message

    def test_need_revision_false_no_revised_text_ok(self):
        input_data = _make_input("这是原文。")
        result = LanguageReviewResult(
            paragraph_uid="P000001",
            status="success",
            need_revision=False,
            original_text="这是原文。",
            revised_text=None,
            risk_level=RiskLevel.LOW,
        )
        fixed = validate_language_review_result(result, input_data)
        assert fixed.revised_text is None
        assert fixed.error_message is None


class TestPromptBuilder:
    def test_prompt_contains_no_modify_formula(self):
        input_data = _make_input("这是一段正文。")
        prompt = build_language_review_prompt(input_data)
        assert "不得修改公式" in prompt or "不修改公式" in prompt

    def test_prompt_contains_strict_json(self):
        input_data = _make_input("这是一段正文。")
        prompt = build_language_review_prompt(input_data)
        assert "严格 JSON" in prompt or "严格JSON" in prompt

    def test_prompt_contains_current_text(self):
        input_data = _make_input("这是一段正文。")
        prompt = build_language_review_prompt(input_data)
        assert "这是一段正文。" in prompt

    def test_prompt_contains_context_when_provided(self):
        input_data = LanguageReviewInput(
            paragraph_uid="P000001",
            paragraph_type=ParagraphType.BODY,
            current_text="当前段落。",
            previous_text="上一段。",
            next_text="下一段。",
        )
        prompt = build_language_review_prompt(input_data)
        assert "上一段。" in prompt
        assert "下一段。" in prompt

    def test_prompt_contains_review_strength(self):
        input_data = LanguageReviewInput(
            paragraph_uid="P000001",
            paragraph_type=ParagraphType.BODY,
            current_text="当前段落。",
            review_strength=ReviewStrength.STRICT,
        )
        prompt = build_language_review_prompt(input_data)
        assert "strict" in prompt
