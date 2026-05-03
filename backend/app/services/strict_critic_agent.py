"""Phase 8C: Strict critic agent — simulates a tough external reviewer.

Analyses a DocumentLogicContext together with the GlobalLogicReviewResult
produced by the rule-based engine (Phase 8B) and generates findings from
the perspective of a demanding academic peer reviewer.

This is a standalone module — it does not modify the pipeline, output
generators, or any other existing service.
"""

from __future__ import annotations

from app.core.enums import RiskLevel
from app.schemas.logic import (
    ChapterSummary,
    DocumentLogicContext,
    GlobalLogicReviewResult,
    StrictCriticFinding,
    StrictCriticResult,
)

# ---------------------------------------------------------------------------
# Keyword / phrase sets
# ---------------------------------------------------------------------------

_OVERCLAIM_PHRASES = (
    "完全解决", "显著提升", "彻底解决", "证明了", "最优",
    "首次", "创新性", "突破性", "novel", "first",
)

_METHOD_KEYWORDS = ("方法", "method", "methodology")
_CONCLUSION_KEYWORDS = ("结论", "conclusion", "总结")
_EVIDENCE_KEYWORDS = ("实验", "结果", "result", "experiment", "evaluation", "分析")
_EMPTY_BODY_MARKER = "无可审校正文段落"

# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------


def _heading_text_lower(ch: ChapterSummary) -> str:
    return ch.heading_text.lower()


def _has_keyword(text: str, keywords: tuple[str, ...]) -> bool:
    low = text.lower()
    return any(kw in low for kw in keywords)


def _has_overclaim(text: str) -> bool:
    return _has_keyword(text, _OVERCLAIM_PHRASES)


def _issue_types_in_review(review: GlobalLogicReviewResult) -> set[str]:
    return {issue.issue_type for issue in review.issues}


# ---------------------------------------------------------------------------
# Rule 1: conclusion_without_evidence
# ---------------------------------------------------------------------------


def _check_conclusion_without_evidence(
    ctx: DocumentLogicContext,
    review: GlobalLogicReviewResult,
) -> list[StrictCriticFinding]:
    """Conclusion chapter exists but evidence section is missing."""
    issue_types = _issue_types_in_review(review)
    if "missing_evidence_section" not in issue_types:
        return []

    # Find the conclusion chapter uid
    conclusion_uid: str | None = None
    for ch in ctx.chapter_summaries:
        if _has_keyword(ch.heading_text, _CONCLUSION_KEYWORDS):
            conclusion_uid = ch.heading_uid
            break

    if conclusion_uid is None:
        return []

    return [
        StrictCriticFinding(
            finding_type="conclusion_without_evidence",
            title="结论缺乏实验数据支撑",
            critique="文档包含结论章节，但缺少实验或结果章节。结论中的断言缺乏数据支撑，"
                     "审稿人可能会要求补充实验验证。",
            evidence=["缺少实验/结果/评估章节"],
            recommendation="补充实验设计与结果分析章节，为结论提供数据支撑。",
            severity=RiskLevel.HIGH,
            confidence=0.9,
            related_issue_types=["missing_evidence_section"],
            related_heading_uid=conclusion_uid,
        ),
    ]


# ---------------------------------------------------------------------------
# Rule 2: method_without_detail
# ---------------------------------------------------------------------------


def _check_method_without_detail(
    ctx: DocumentLogicContext,
) -> list[StrictCriticFinding]:
    """Method chapter exists but its summary is too short or empty."""
    findings: list[StrictCriticFinding] = []
    for ch in ctx.chapter_summaries:
        if not _has_keyword(ch.heading_text, _METHOD_KEYWORDS):
            continue
        summary_short = len(ch.summary) < 20
        summary_empty = _EMPTY_BODY_MARKER in ch.summary
        if summary_short or summary_empty:
            findings.append(
                StrictCriticFinding(
                    finding_type="method_without_detail",
                    title="方法描述不够详细",
                    critique=f"章节「{ch.heading_text}」的内容过于简略，"
                             "无法让审稿人判断研究方法的可复现性。",
                    evidence=[f"章节摘要长度: {len(ch.summary)} 字"],
                    recommendation="详细描述实验设计、参数设置、数据来源等关键信息。",
                    severity=RiskLevel.MEDIUM,
                    confidence=0.7,
                    related_issue_types=["missing_method_section"],
                    related_heading_uid=ch.heading_uid,
                ),
            )
    return findings


# ---------------------------------------------------------------------------
# Rule 3: overclaim_in_abstract
# ---------------------------------------------------------------------------


def _check_overclaim_in_abstract(
    ctx: DocumentLogicContext,
) -> list[StrictCriticFinding]:
    """Document summary contains overclaiming phrases."""
    if not ctx.document_summary:
        return []
    if not _has_overclaim(ctx.document_summary):
        return []

    matched = [p for p in _OVERCLAIM_PHRASES if p in ctx.document_summary.lower()]
    return [
        StrictCriticFinding(
            finding_type="overclaim_in_abstract",
            title="全文摘要存在过度宣称",
            critique="全文摘要中使用了过强的表述，可能引起审稿人对研究客观性的质疑。",
            evidence=[f"触发短语: {', '.join(matched)}"],
            recommendation="使用更审慎的表述，避免绝对化用语。",
            severity=RiskLevel.HIGH,
            confidence=0.8,
            related_issue_types=["overstrong_conclusion"],
        ),
    ]


# ---------------------------------------------------------------------------
# Rule 4: logic_gap_between_chapters
# ---------------------------------------------------------------------------


def _check_logic_gap_between_chapters(
    ctx: DocumentLogicContext,
) -> list[StrictCriticFinding]:
    """Adjacent chapters have non-empty key_claims with zero overlap."""
    findings: list[StrictCriticFinding] = []
    chapters = ctx.chapter_summaries
    for i in range(len(chapters) - 1):
        curr = chapters[i]
        nxt = chapters[i + 1]
        if not curr.key_claims or not nxt.key_claims:
            continue
        curr_set = set(curr.key_claims)
        nxt_set = set(nxt.key_claims)
        if curr_set.isdisjoint(nxt_set):
            findings.append(
                StrictCriticFinding(
                    finding_type="logic_gap_between_chapters",
                    title=f"「{curr.heading_text}」与「{nxt.heading_text}」逻辑衔接不足",
                    critique="相邻章节的核心论点无交集，可能存在逻辑跳跃。",
                    evidence=[
                        f"{curr.heading_text} claims: {curr.key_claims}",
                        f"{nxt.heading_text} claims: {nxt.key_claims}",
                    ],
                    recommendation="在章节之间增加过渡段落，明确逻辑衔接关系。",
                    severity=RiskLevel.MEDIUM,
                    confidence=0.5,
                    related_issue_types=["weak_structure"],
                    related_heading_uid=nxt.heading_uid,
                ),
            )
    return findings


# ---------------------------------------------------------------------------
# Rule 5: unsupported_claim_in_chapter
# ---------------------------------------------------------------------------


def _check_unsupported_claim_in_chapter(
    ctx: DocumentLogicContext,
) -> list[StrictCriticFinding]:
    """Chapter summary has overclaiming phrases but very little content."""
    findings: list[StrictCriticFinding] = []
    for ch in ctx.chapter_summaries:
        if not _has_overclaim(ch.summary):
            continue
        if ch.section_count > 0:
            continue
        # Check paragraph count via section_summaries
        para_count = 0
        for sec in ctx.section_summaries:
            if sec.heading_uid == ch.heading_uid:
                para_count += sec.paragraph_count
        if para_count >= 2:
            continue
        matched = [p for p in _OVERCLAIM_PHRASES if p in ch.summary.lower()]
        findings.append(
            StrictCriticFinding(
                finding_type="unsupported_claim_in_chapter",
                title=f"章节「{ch.heading_text}」含未充分论证的强断言",
                critique=f"章节「{ch.heading_text}」的摘要中包含过强表述，"
                         "但该章节内容极少，无法支撑这些断言。",
                evidence=[f"触发短语: {', '.join(matched)}",
                          f"section_count={ch.section_count}"],
                recommendation="补充论证内容，或弱化表述。",
                severity=RiskLevel.HIGH,
                confidence=0.7,
                related_issue_types=["overstrong_conclusion"],
                related_heading_uid=ch.heading_uid,
            ),
        )
    return findings


# ---------------------------------------------------------------------------
# Rule 6: amplify_existing_high_risk
# ---------------------------------------------------------------------------


def _check_amplify_existing_high_risk(
    review: GlobalLogicReviewResult,
) -> list[StrictCriticFinding]:
    """Convert HIGH/CRITICAL issues from global review into critic findings."""
    findings: list[StrictCriticFinding] = []
    for issue in review.issues:
        if issue.severity not in (RiskLevel.HIGH, RiskLevel.CRITICAL):
            continue
        findings.append(
            StrictCriticFinding(
                finding_type="amplified_high_risk",
                title=f"[审稿人关注] {issue.title}",
                critique=f"全局逻辑审查已标记此问题为{issue.severity.value}级风险。"
                         f"审稿人视角：{issue.description}",
                evidence=issue.evidence,
                recommendation=issue.suggestion,
                severity=issue.severity,
                confidence=0.9,
                related_issue_types=[issue.issue_type],
                related_heading_uid=issue.related_heading_uid,
                related_paragraph_uids=issue.related_paragraph_uids,
            ),
        )
    return findings


# ---------------------------------------------------------------------------
# Summary builder
# ---------------------------------------------------------------------------


def _build_critic_summary(findings: list[StrictCriticFinding]) -> str:
    if not findings:
        return "严格审稿人未发现显著问题。"
    high_count = sum(
        1 for f in findings
        if f.severity in (RiskLevel.HIGH, RiskLevel.CRITICAL)
    )
    return (
        f"严格审稿人共发现 {len(findings)} 个问题，"
        f"其中 {high_count} 个为高风险或严重问题。"
    )


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def run_strict_critic(
    context: DocumentLogicContext,
    logic_review: GlobalLogicReviewResult,
) -> StrictCriticResult:
    """Run the strict critic agent on the given context and review result."""
    # Guard: empty context
    has_content = (
        context.outline.roots
        or context.outline.heading_count > 0
        or context.paragraph_summaries
        or context.section_summaries
        or context.chapter_summaries
        or context.document_summary
    )
    if not has_content and logic_review.status == "skipped":
        return StrictCriticResult(
            status="skipped",
            summary="无可审查内容，严格审稿人跳过。",
        )

    findings: list[StrictCriticFinding] = []
    findings.extend(_check_conclusion_without_evidence(context, logic_review))
    findings.extend(_check_method_without_detail(context))
    findings.extend(_check_overclaim_in_abstract(context))
    findings.extend(_check_logic_gap_between_chapters(context))
    findings.extend(_check_unsupported_claim_in_chapter(context))
    findings.extend(_check_amplify_existing_high_risk(logic_review))

    return StrictCriticResult(
        status="success",
        findings=findings,
        summary=_build_critic_summary(findings),
    )
