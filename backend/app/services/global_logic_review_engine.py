"""Phase 8B: Rule-based global logic review engine.

Checks a DocumentLogicContext for macro-level structural logic issues
in academic papers. This is a standalone module -- it does not modify
the pipeline, output generators, or any other existing service.
"""

from __future__ import annotations

from app.core.enums import RiskLevel
from app.schemas.logic import (
    DocumentLogicContext,
    GlobalLogicReviewResult,
    LogicIssue,
)

# ---------------------------------------------------------------------------
# Keyword groups for key-section detection
# ---------------------------------------------------------------------------

_ABSTRACT_KEYWORDS = ("摘要", "abstract")
_INTRODUCTION_KEYWORDS = ("引言", "绪论", "introduction")
_CONCLUSION_KEYWORDS = ("结论", "conclusion", "总结")
_METHOD_KEYWORDS = ("方法", "method", "methodology")
_EVIDENCE_KEYWORDS = ("实验", "结果", "result", "experiment", "evaluation", "分析")

# Trigger phrases for overstrong-conclusion detection
_OVERSTRONG_PHRASES = ("完全解决", "显著提升", "彻底解决", "证明了", "最优")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _collect_all_heading_texts(ctx: DocumentLogicContext) -> list[str]:
    """Gather heading texts from chapter summaries + section summaries."""
    texts: list[str] = []
    for ch in ctx.chapter_summaries:
        texts.append(ch.heading_text)
    for sec in ctx.section_summaries:
        texts.append(sec.heading_text)
    return texts


def _any_keyword_in_headings(
    heading_texts: list[str], keywords: tuple[str, ...],
) -> bool:
    """Return True if any heading text contains any of the keywords."""
    for ht in heading_texts:
        lower = ht.lower()
        for kw in keywords:
            if kw in lower:
                return True
    return False


def _build_summary(issues: list[LogicIssue]) -> str:
    """Build a human-readable summary line from the issue list."""
    if not issues:
        return "全局逻辑审查完成，未发现明显结构问题。"
    high = sum(
        1 for i in issues
        if i.severity in (RiskLevel.HIGH, RiskLevel.CRITICAL)
    )
    medium = sum(1 for i in issues if i.severity == RiskLevel.MEDIUM)
    low = sum(1 for i in issues if i.severity == RiskLevel.LOW)
    return (
        f"全局逻辑审查完成，发现 {len(issues)} 个结构逻辑问题"
        f"（高风险 {high} 个，中风险 {medium} 个，低风险 {low} 个）。"
    )


# ---------------------------------------------------------------------------
# Individual rule checkers
# ---------------------------------------------------------------------------


def _check_empty_context(
    ctx: DocumentLogicContext,
) -> GlobalLogicReviewResult | None:
    """Rule 1: entirely empty context -> skip."""
    if (
        not ctx.outline.roots
        and ctx.outline.heading_count == 0
        and not ctx.paragraph_summaries
        and not ctx.section_summaries
        and not ctx.chapter_summaries
        and not ctx.document_summary
    ):
        return GlobalLogicReviewResult(
            status="skipped",
            issues=[],
            summary="文档无可审查内容，跳过全局逻辑审查。",
        )
    return None


def _check_missing_outline(ctx: DocumentLogicContext) -> LogicIssue | None:
    """Rule 2: no headings but paragraphs exist."""
    if ctx.outline.heading_count == 0 and ctx.paragraph_summaries:
        return LogicIssue(
            issue_type="missing_outline",
            title="论文缺少标题结构",
            description="未检测到任何标题段落，论文缺少明确的章节结构。",
            suggestion="建议按照学术论文规范添加章节标题（如绪论、方法、结果、结论等）。",
            severity=RiskLevel.MEDIUM,
        )
    return None


def _check_weak_structure(ctx: DocumentLogicContext) -> LogicIssue | None:
    """Rule 3: only one top-level chapter."""
    if len(ctx.outline.roots) != 1:
        return None
    root = ctx.outline.roots[0]
    return LogicIssue(
        issue_type="weak_structure",
        title="论文结构可能过于单薄",
        description="仅检测到一个顶级章节，论文结构可能不够完整。",
        suggestion="建议检查是否遗漏了其他章节标题，或考虑拆分为多个章节。",
        severity=RiskLevel.MEDIUM,
        related_heading_uid=root.paragraph_uid,
    )


def _check_key_sections(heading_texts: list[str]) -> list[LogicIssue]:
    """Rule 4 + 5: missing abstract / introduction / conclusion / method / evidence."""
    issues: list[LogicIssue] = []

    checks = [
        (_ABSTRACT_KEYWORDS, "missing_abstract", "摘要", RiskLevel.MEDIUM),
        (_INTRODUCTION_KEYWORDS, "missing_introduction", "引言/绪论", RiskLevel.HIGH),
        (_CONCLUSION_KEYWORDS, "missing_conclusion", "结论", RiskLevel.HIGH),
        (_METHOD_KEYWORDS, "missing_method_section", "方法", RiskLevel.MEDIUM),
        (_EVIDENCE_KEYWORDS, "missing_evidence_section", "实验/结果", RiskLevel.MEDIUM),
    ]

    for keywords, issue_type, label, severity in checks:
        if not _any_keyword_in_headings(heading_texts, keywords):
            issues.append(LogicIssue(
                issue_type=issue_type,
                title=f"缺少{label}章节",
                description=f"未检测到包含{label}相关关键词的章节标题。",
                suggestion=f"建议添加{label}相关章节，确保论文结构完整。",
                severity=severity,
            ))

    return issues


def _check_overstrong_conclusion(ctx: DocumentLogicContext) -> list[LogicIssue]:
    """Rule 6: overstrong language in summaries."""
    issues: list[LogicIssue] = []

    # Check document_summary
    for phrase in _OVERSTRONG_PHRASES:
        if phrase in ctx.document_summary:
            issues.append(LogicIssue(
                issue_type="overstrong_conclusion",
                title="结论表述过强",
                description=f"全文摘要中出现过强表述“{phrase}”，缺乏充分证据支撑。",
                evidence=[ctx.document_summary],
                suggestion="建议弱化绝对化表述，使用更审慎的措辞。",
                severity=RiskLevel.HIGH,
            ))

    # Check each chapter summary
    for ch in ctx.chapter_summaries:
        for phrase in _OVERSTRONG_PHRASES:
            if phrase in ch.summary:
                issues.append(LogicIssue(
                    issue_type="overstrong_conclusion",
                    title="结论表述过强",
                    description=(
                        f"章节“{ch.heading_text}”的摘要中"
                        f"出现过强表述“{phrase}”，缺乏充分证据支撑。"
                    ),
                    evidence=[ch.summary],
                    suggestion="建议弱化绝对化表述，使用更审慎的措辞。",
                    severity=RiskLevel.HIGH,
                    related_heading_uid=ch.heading_uid,
                ))

    return issues


def _check_heading_content_mismatch(
    ctx: DocumentLogicContext,
) -> list[LogicIssue]:
    """Rule 7: heading exists but section/chapter has no real body summary."""
    issues: list[LogicIssue] = []

    for sec in ctx.section_summaries:
        if not sec.summary or "无可审校正文段落" in sec.summary:
            issues.append(LogicIssue(
                issue_type="heading_content_mismatch",
                title="章节标题与内容不匹配",
                description=f"章节“{sec.heading_text}”下未检测到有效正文内容。",
                suggestion="建议检查该章节是否缺少正文，或标题层级是否正确。",
                severity=RiskLevel.LOW,
                related_heading_uid=sec.heading_uid,
            ))

    for ch in ctx.chapter_summaries:
        if not ch.summary or "无可审校正文段落" in ch.summary:
            issues.append(LogicIssue(
                issue_type="heading_content_mismatch",
                title="章节标题与内容不匹配",
                description=f"章节“{ch.heading_text}”下未检测到有效正文内容。",
                suggestion="建议检查该章节是否缺少正文，或标题层级是否正确。",
                severity=RiskLevel.LOW,
                related_heading_uid=ch.heading_uid,
            ))

    return issues


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def run_global_logic_review(
    context: DocumentLogicContext,
) -> GlobalLogicReviewResult:
    """Run rule-based global logic review on a document context.

    Returns a GlobalLogicReviewResult with detected structural issues.
    """
    # Rule 1: empty context -> skip
    skipped = _check_empty_context(context)
    if skipped is not None:
        return skipped

    issues: list[LogicIssue] = []

    # Rule 2: missing outline
    issue = _check_missing_outline(context)
    if issue:
        issues.append(issue)

    # Rule 3: weak structure
    issue = _check_weak_structure(context)
    if issue:
        issues.append(issue)

    # Rule 4 + 5: key section checks
    heading_texts = _collect_all_heading_texts(context)
    issues.extend(_check_key_sections(heading_texts))

    # Rule 6: overstrong conclusion
    issues.extend(_check_overstrong_conclusion(context))

    # Rule 7: heading-content mismatch
    issues.extend(_check_heading_content_mismatch(context))

    return GlobalLogicReviewResult(
        status="success",
        issues=issues,
        summary=_build_summary(issues),
    )
