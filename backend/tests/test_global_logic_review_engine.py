"""Tests for Phase 8B: global_logic_review_engine."""

from pydantic import Field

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
)
from app.services.global_logic_review_engine import run_global_logic_review


# ---------------------------------------------------------------------------
# Helpers to build test contexts
# ---------------------------------------------------------------------------


def _make_heading(uid: str, text: str, level: int = 1) -> HeadingNode:
    return HeadingNode(
        paragraph_uid=uid,
        paragraph_index=0,
        text=text,
        level=level,
    )


def _make_outline(*roots: HeadingNode) -> DocumentOutline:
    return DocumentOutline(
        roots=list(roots),
        heading_count=len(roots),
        max_depth=1 if roots else 0,
    )


def _make_chapter(uid: str, text: str, summary: str = "正常摘要") -> ChapterSummary:
    return ChapterSummary(
        heading_uid=uid,
        heading_text=text,
        summary=summary,
    )


def _make_section(
    uid: str, text: str, level: int = 2, summary: str = "正常摘要",
) -> SectionSummary:
    return SectionSummary(
        heading_uid=uid,
        heading_text=text,
        level=level,
        summary=summary,
    )


def _make_para_summary(uid: str, summary: str = "段落摘要") -> ParagraphSummaryItem:
    return ParagraphSummaryItem(paragraph_uid=uid, summary=summary, word_count=10)


def _healthy_context() -> DocumentLogicContext:
    """A well-structured document with all key sections."""
    roots = [
        _make_heading("H1", "摘要"),
        _make_heading("H2", "引言"),
        _make_heading("H3", "方法"),
        _make_heading("H4", "实验与结果"),
        _make_heading("H5", "结论"),
    ]
    return DocumentLogicContext(
        outline=DocumentOutline(
            roots=roots, heading_count=5, max_depth=1,
        ),
        paragraph_summaries=[_make_para_summary("P1")],
        section_summaries=[],
        chapter_summaries=[
            _make_chapter("H1", "摘要"),
            _make_chapter("H2", "引言"),
            _make_chapter("H3", "方法"),
            _make_chapter("H4", "实验与结果"),
            _make_chapter("H5", "结论"),
        ],
        document_summary="本文提出了一种方法并进行了验证。",
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestEmptyContext:
    def test_empty_context_returns_skipped(self):
        ctx = DocumentLogicContext()
        result = run_global_logic_review(ctx)
        assert result.status == "skipped"
        assert result.issues == []
        assert "无可审查内容" in result.summary


class TestMissingOutline:
    def test_missing_outline_with_paragraphs(self):
        ctx = DocumentLogicContext(
            paragraph_summaries=[_make_para_summary("P1")],
        )
        result = run_global_logic_review(ctx)
        types = [i.issue_type for i in result.issues]
        assert "missing_outline" in types


class TestWeakStructure:
    def test_single_chapter_weak_structure(self):
        ctx = DocumentLogicContext(
            outline=_make_outline(_make_heading("H1", "唯一章节")),
            chapter_summaries=[_make_chapter("H1", "唯一章节")],
            paragraph_summaries=[_make_para_summary("P1")],
            document_summary="摘要文本",
        )
        result = run_global_logic_review(ctx)
        types = [i.issue_type for i in result.issues]
        assert "weak_structure" in types
        ws = [i for i in result.issues if i.issue_type == "weak_structure"][0]
        assert ws.related_heading_uid == "H1"


class TestMissingSections:
    def _ctx_with_chapters(self, *names: str) -> DocumentLogicContext:
        roots = [_make_heading(f"H{i}", n) for i, n in enumerate(names)]
        chapters = [_make_chapter(f"H{i}", n) for i, n in enumerate(names)]
        return DocumentLogicContext(
            outline=DocumentOutline(
                roots=roots, heading_count=len(roots), max_depth=1,
            ),
            paragraph_summaries=[_make_para_summary("P1")],
            chapter_summaries=chapters,
            document_summary="摘要",
        )

    def test_missing_abstract(self):
        ctx = self._ctx_with_chapters("引言", "方法", "实验", "结论")
        result = run_global_logic_review(ctx)
        types = [i.issue_type for i in result.issues]
        assert "missing_abstract" in types
        issue = [i for i in result.issues if i.issue_type == "missing_abstract"][0]
        assert issue.severity == RiskLevel.MEDIUM

    def test_missing_introduction(self):
        ctx = self._ctx_with_chapters("摘要", "方法", "实验", "结论")
        result = run_global_logic_review(ctx)
        types = [i.issue_type for i in result.issues]
        assert "missing_introduction" in types
        issue = [i for i in result.issues if i.issue_type == "missing_introduction"][0]
        assert issue.severity == RiskLevel.HIGH

    def test_missing_conclusion(self):
        ctx = self._ctx_with_chapters("摘要", "引言", "方法", "实验")
        result = run_global_logic_review(ctx)
        types = [i.issue_type for i in result.issues]
        assert "missing_conclusion" in types
        issue = [i for i in result.issues if i.issue_type == "missing_conclusion"][0]
        assert issue.severity == RiskLevel.HIGH

    def test_missing_method_section(self):
        ctx = self._ctx_with_chapters("摘要", "引言", "实验", "结论")
        result = run_global_logic_review(ctx)
        types = [i.issue_type for i in result.issues]
        assert "missing_method_section" in types
        issue = [i for i in result.issues if i.issue_type == "missing_method_section"][0]
        assert issue.severity == RiskLevel.MEDIUM

    def test_missing_evidence_section(self):
        ctx = self._ctx_with_chapters("摘要", "引言", "方法", "结论")
        result = run_global_logic_review(ctx)
        types = [i.issue_type for i in result.issues]
        assert "missing_evidence_section" in types
        issue = [i for i in result.issues if i.issue_type == "missing_evidence_section"][0]
        assert issue.severity == RiskLevel.MEDIUM


class TestOverstrongConclusion:
    def test_overstrong_in_document_summary(self):
        ctx = _healthy_context()
        ctx.document_summary = "本方法完全解决了该领域的核心问题。"
        result = run_global_logic_review(ctx)
        overstrong = [i for i in result.issues if i.issue_type == "overstrong_conclusion"]
        assert len(overstrong) >= 1
        assert overstrong[0].severity == RiskLevel.HIGH

    def test_overstrong_in_chapter_summary(self):
        ctx = _healthy_context()
        ctx.chapter_summaries[4] = _make_chapter(
            "H5", "结论", summary="实验证明该方法是最优的。",
        )
        result = run_global_logic_review(ctx)
        overstrong = [i for i in result.issues if i.issue_type == "overstrong_conclusion"]
        assert len(overstrong) >= 1
        matched = [i for i in overstrong if i.related_heading_uid == "H5"]
        assert len(matched) >= 1


class TestHeadingContentMismatch:
    def test_section_with_empty_body(self):
        ctx = _healthy_context()
        ctx.section_summaries = [
            _make_section("S1", "背景", summary="本节（背景）无可审校正文段落。"),
        ]
        result = run_global_logic_review(ctx)
        mismatch = [i for i in result.issues if i.issue_type == "heading_content_mismatch"]
        assert len(mismatch) >= 1
        assert mismatch[0].related_heading_uid == "S1"
        assert mismatch[0].severity == RiskLevel.LOW


class TestHealthyStructure:
    def test_healthy_basic_structure(self):
        ctx = _healthy_context()
        result = run_global_logic_review(ctx)
        assert result.status == "success"
        high_or_critical = [
            i for i in result.issues
            if i.severity in (RiskLevel.HIGH, RiskLevel.CRITICAL)
        ]
        assert len(high_or_critical) == 0


class TestMultipleIssues:
    def test_combined_issues(self):
        ctx = DocumentLogicContext(
            outline=DocumentOutline(
                roots=[
                    _make_heading("H1", "引言"),
                    _make_heading("H2", "方法"),
                ],
                heading_count=2,
                max_depth=1,
            ),
            paragraph_summaries=[_make_para_summary("P1")],
            chapter_summaries=[
                _make_chapter("H1", "引言"),
                _make_chapter("H2", "方法"),
            ],
            document_summary="本方法完全解决了问题。",
        )
        result = run_global_logic_review(ctx)
        types = {i.issue_type for i in result.issues}
        # Missing abstract, conclusion, evidence + overstrong
        assert "missing_abstract" in types
        assert "overstrong_conclusion" in types


class TestDefaultFactoryFields:
    def test_logic_issue_defaults(self):
        issue = LogicIssue(
            issue_type="test",
            title="test",
            description="test",
            suggestion="test",
        )
        assert issue.evidence == []
        assert issue.related_paragraph_uids == []
        assert issue.related_heading_uid is None
        assert issue.severity == RiskLevel.MEDIUM

    def test_global_logic_review_result_defaults(self):
        result = GlobalLogicReviewResult()
        assert result.status == "success"
        assert result.issues == []
        assert result.summary == ""
