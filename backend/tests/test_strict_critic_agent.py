"""Tests for Phase 8C: strict_critic_agent."""

from app.core.enums import RiskLevel
from app.schemas.logic import (
    ChapterSummary,
    DocumentLogicContext,
    DocumentOutline,
    GlobalLogicReviewResult,
    HeadingNode,
    LogicIssue,
    ParagraphSummaryItem,
    SectionSummary,
    StrictCriticFinding,
    StrictCriticResult,
)
from app.services.strict_critic_agent import run_strict_critic


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_heading(uid: str, text: str, level: int = 1) -> HeadingNode:
    return HeadingNode(paragraph_uid=uid, paragraph_index=0, text=text, level=level)


def _make_outline(*roots: HeadingNode) -> DocumentOutline:
    return DocumentOutline(
        roots=list(roots), heading_count=len(roots), max_depth=1 if roots else 0,
    )


def _make_chapter(
    uid: str, text: str, summary: str = "正常摘要",
    section_count: int = 0, key_claims: list[str] | None = None,
) -> ChapterSummary:
    return ChapterSummary(
        heading_uid=uid, heading_text=text, summary=summary,
        section_count=section_count, key_claims=key_claims or [],
    )


def _make_para_summary(uid: str, summary: str = "段落摘要") -> ParagraphSummaryItem:
    return ParagraphSummaryItem(paragraph_uid=uid, summary=summary, word_count=10)


def _make_issue(
    issue_type: str, severity: RiskLevel = RiskLevel.MEDIUM,
    heading_uid: str | None = None,
) -> LogicIssue:
    return LogicIssue(
        issue_type=issue_type, title=issue_type, description="desc",
        suggestion="fix", severity=severity, related_heading_uid=heading_uid,
    )


def _healthy_context() -> DocumentLogicContext:
    roots = [
        _make_heading("H1", "摘要"),
        _make_heading("H2", "引言"),
        _make_heading("H3", "方法"),
        _make_heading("H4", "实验与结果"),
        _make_heading("H5", "结论"),
    ]
    return DocumentLogicContext(
        outline=_make_outline(*roots),
        paragraph_summaries=[_make_para_summary("P1")],
        chapter_summaries=[
            _make_chapter("H1", "摘要", summary="本文提出了一种方法。"),
            _make_chapter("H2", "引言", summary="研究背景和动机。"),
            _make_chapter("H3", "方法", summary="详细描述了实验方法和参数设置，包括数据预处理流程和模型训练策略。"),
            _make_chapter("H4", "实验与结果", summary="实验结果表明方法有效。"),
            _make_chapter("H5", "结论", summary="总结了研究成果和不足之处。"),
        ],
        document_summary="本文提出了一种方法并进行了验证。",
    )


def _healthy_review() -> GlobalLogicReviewResult:
    return GlobalLogicReviewResult(status="success", issues=[], summary="无问题")


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestEmptyInputs:
    def test_empty_context_and_skipped_review(self):
        ctx = DocumentLogicContext()
        review = GlobalLogicReviewResult(status="skipped", summary="跳过")
        result = run_strict_critic(ctx, review)
        assert result.status == "skipped"
        assert result.findings == []

    def test_empty_context_with_normal_review(self):
        ctx = DocumentLogicContext()
        review = _healthy_review()
        result = run_strict_critic(ctx, review)
        assert result.status == "success"


class TestConclusionWithoutEvidence:
    def test_conclusion_exists_but_no_evidence(self):
        ctx = _healthy_context()
        review = GlobalLogicReviewResult(
            status="success",
            issues=[_make_issue("missing_evidence_section", RiskLevel.MEDIUM)],
        )
        result = run_strict_critic(ctx, review)
        types = [f.finding_type for f in result.findings]
        assert "conclusion_without_evidence" in types
        finding = [f for f in result.findings
                   if f.finding_type == "conclusion_without_evidence"][0]
        assert finding.severity == RiskLevel.HIGH
        assert finding.confidence == 0.9
        assert "missing_evidence_section" in finding.related_issue_types

    def test_conclusion_with_evidence_no_finding(self):
        ctx = _healthy_context()
        review = _healthy_review()
        result = run_strict_critic(ctx, review)
        types = [f.finding_type for f in result.findings]
        assert "conclusion_without_evidence" not in types


class TestMethodWithoutDetail:
    def test_method_summary_too_short(self):
        ctx = _healthy_context()
        ctx.chapter_summaries[2] = _make_chapter("H3", "方法", summary="简短")
        review = _healthy_review()
        result = run_strict_critic(ctx, review)
        types = [f.finding_type for f in result.findings]
        assert "method_without_detail" in types
        finding = [f for f in result.findings
                   if f.finding_type == "method_without_detail"][0]
        assert finding.severity == RiskLevel.MEDIUM
        assert finding.related_heading_uid == "H3"

    def test_method_summary_adequate(self):
        ctx = _healthy_context()
        review = _healthy_review()
        result = run_strict_critic(ctx, review)
        types = [f.finding_type for f in result.findings]
        assert "method_without_detail" not in types


class TestOverclaimInAbstract:
    def test_overclaim_detected(self):
        ctx = _healthy_context()
        ctx.document_summary = "本方法完全解决了该领域的核心问题。"
        review = _healthy_review()
        result = run_strict_critic(ctx, review)
        types = [f.finding_type for f in result.findings]
        assert "overclaim_in_abstract" in types
        finding = [f for f in result.findings
                   if f.finding_type == "overclaim_in_abstract"][0]
        assert finding.severity == RiskLevel.HIGH
        assert "overstrong_conclusion" in finding.related_issue_types

    def test_no_overclaim(self):
        ctx = _healthy_context()
        review = _healthy_review()
        result = run_strict_critic(ctx, review)
        types = [f.finding_type for f in result.findings]
        assert "overclaim_in_abstract" not in types


class TestLogicGapBetweenChapters:
    def test_gap_detected_with_disjoint_claims(self):
        ctx = _healthy_context()
        ctx.chapter_summaries[1] = _make_chapter(
            "H2", "引言", key_claims=["深度学习", "文本分类"],
        )
        ctx.chapter_summaries[2] = _make_chapter(
            "H3", "方法", summary="详细描述了实验方法和参数设置。",
            key_claims=["图像识别", "卷积网络"],
        )
        review = _healthy_review()
        result = run_strict_critic(ctx, review)
        types = [f.finding_type for f in result.findings]
        assert "logic_gap_between_chapters" in types
        finding = [f for f in result.findings
                   if f.finding_type == "logic_gap_between_chapters"][0]
        assert finding.severity == RiskLevel.MEDIUM
        assert finding.confidence == 0.5

    def test_no_gap_when_claims_empty(self):
        ctx = _healthy_context()
        review = _healthy_review()
        result = run_strict_critic(ctx, review)
        types = [f.finding_type for f in result.findings]
        assert "logic_gap_between_chapters" not in types


class TestUnsupportedClaimInChapter:
    def test_strong_claim_few_paragraphs(self):
        ctx = _healthy_context()
        ctx.chapter_summaries[3] = _make_chapter(
            "H4", "实验与结果", summary="本方法首次实现了突破性进展。",
            section_count=0,
        )
        review = _healthy_review()
        result = run_strict_critic(ctx, review)
        types = [f.finding_type for f in result.findings]
        assert "unsupported_claim_in_chapter" in types
        finding = [f for f in result.findings
                   if f.finding_type == "unsupported_claim_in_chapter"][0]
        assert finding.severity == RiskLevel.HIGH
        assert finding.related_heading_uid == "H4"

    def test_strong_claim_with_sections_no_finding(self):
        ctx = _healthy_context()
        ctx.chapter_summaries[3] = _make_chapter(
            "H4", "实验与结果", summary="本方法首次实现了突破性进展。",
            section_count=3,
        )
        review = _healthy_review()
        result = run_strict_critic(ctx, review)
        types = [f.finding_type for f in result.findings]
        assert "unsupported_claim_in_chapter" not in types


class TestAmplifyHighRisk:
    def test_high_risk_amplified(self):
        ctx = _healthy_context()
        review = GlobalLogicReviewResult(
            status="success",
            issues=[
                _make_issue("overstrong_conclusion", RiskLevel.HIGH, "H5"),
                _make_issue("empty_chapter", RiskLevel.MEDIUM, "H3"),
            ],
        )
        result = run_strict_critic(ctx, review)
        amplified = [f for f in result.findings
                     if f.finding_type == "amplified_high_risk"]
        assert len(amplified) == 1
        assert amplified[0].severity == RiskLevel.HIGH
        assert amplified[0].confidence == 0.9
        assert "overstrong_conclusion" in amplified[0].related_issue_types

    def test_medium_risk_not_amplified(self):
        ctx = _healthy_context()
        review = GlobalLogicReviewResult(
            status="success",
            issues=[_make_issue("empty_chapter", RiskLevel.MEDIUM)],
        )
        result = run_strict_critic(ctx, review)
        amplified = [f for f in result.findings
                     if f.finding_type == "amplified_high_risk"]
        assert len(amplified) == 0


class TestHealthyDocument:
    def test_no_findings_for_healthy_doc(self):
        ctx = _healthy_context()
        review = _healthy_review()
        result = run_strict_critic(ctx, review)
        assert result.status == "success"
        assert result.findings == []
        assert "未发现" in result.summary


class TestDefaultFields:
    def test_finding_defaults(self):
        f = StrictCriticFinding(
            finding_type="test", title="t", critique="c", recommendation="r",
        )
        assert f.severity == RiskLevel.MEDIUM
        assert f.confidence == 0.7
        assert f.evidence == []
        assert f.related_issue_types == []
        assert f.related_heading_uid is None
        assert f.related_paragraph_uids == []

    def test_result_defaults(self):
        r = StrictCriticResult()
        assert r.status == "success"
        assert r.findings == []
        assert r.summary == ""
