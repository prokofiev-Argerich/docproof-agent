from __future__ import annotations

import shutil
from pathlib import Path

from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

from app.core.enums import ParagraphType
from app.schemas.document import ParsedParagraph
from app.schemas.format import FormatIssue
from app.schemas.logic import (
    GlobalLogicReviewResult,
    RiskCalibrationResult,
    StrictCriticResult,
)
from app.schemas.review import LanguageReviewResult


def generate_review_docx(
    original_file_path: str,
    output_dir: str,
    safe_original_name: str,
    paragraphs: list[ParsedParagraph],
    format_issues: list[FormatIssue],
    language_results: list[LanguageReviewResult],
    global_logic_result: GlobalLogicReviewResult | None = None,
    strict_critic_result: StrictCriticResult | None = None,
    risk_calibration_result: RiskCalibrationResult | None = None,
) -> str:
    output_path = str(Path(output_dir) / f"{safe_original_name}_AI_review.docx")

    shutil.copy2(original_file_path, output_path)

    doc = Document(output_path)

    lang_map: dict[str, LanguageReviewResult] = {}
    for r in language_results:
        lang_map[r.paragraph_uid] = r

    fmt_map: dict[str, list[FormatIssue]] = {}
    for issue in format_issues:
        uid = issue.paragraph_uid or "global"
        fmt_map.setdefault(uid, []).append(issue)

    relevant_uids = set(lang_map.keys()) | set(fmt_map.keys())
    relevant_uids.discard("global")

    has_content = bool(relevant_uids) or "global" in fmt_map

    doc.add_page_break()

    heading = doc.add_heading("AI 审校建议附录", level=1)
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER

    if not has_content:
        doc.add_paragraph("未发现需要修改的问题。")
        _add_phase8_sections(
            doc, global_logic_result, strict_critic_result, risk_calibration_result,
        )
        doc.save(output_path)
        return output_path

    if "global" in fmt_map:
        _add_global_format_section(doc, fmt_map["global"])

    for para in paragraphs:
        uid = para.uid
        if uid not in relevant_uids:
            continue

        lang_result = lang_map.get(uid)
        fmt_issues_for_para = fmt_map.get(uid, [])

        has_lang = lang_result is not None and (
            lang_result.need_revision or lang_result.language_issues
        )
        has_fmt = bool(fmt_issues_for_para)

        if not has_lang and not has_fmt:
            continue

        _add_paragraph_section(doc, para, lang_result, fmt_issues_for_para)

    _add_phase8_sections(
        doc, global_logic_result, strict_critic_result, risk_calibration_result,
    )

    doc.save(output_path)
    return output_path


def _add_global_format_section(doc: Document, issues: list[FormatIssue]) -> None:
    p = doc.add_paragraph()
    run = p.add_run("全局格式问题")
    run.bold = True
    run.font.size = Pt(12)

    for issue in issues:
        doc.add_paragraph(
            f"  [{issue.severity.value}] {issue.issue_name}: {issue.suggestion}",
        )

    doc.add_paragraph("")


def _add_paragraph_section(
    doc: Document,
    para: ParsedParagraph,
    lang_result: LanguageReviewResult | None,
    fmt_issues: list[FormatIssue],
) -> None:
    p = doc.add_paragraph()
    run = p.add_run(f"{para.uid}  [{para.paragraph_type.value}]")
    run.bold = True
    run.font.size = Pt(11)
    run.font.color.rgb = RGBColor(0, 0, 128)

    if para.paragraph_type == ParagraphType.FORMULA:
        doc.add_paragraph("该段包含公式，已跳过语言审校。")
        if fmt_issues:
            _add_format_issues(doc, fmt_issues)
        return

    orig_text = para.text[:200] + "..." if len(para.text) > 200 else para.text
    doc.add_paragraph(f"原文：{orig_text}")

    if lang_result and lang_result.need_revision and lang_result.revised_text:
        rev = lang_result.revised_text
        rev_text = rev[:200] + "..." if len(rev) > 200 else rev
        doc.add_paragraph(f"修改后：{rev_text}")

    if lang_result and lang_result.language_issues:
        p = doc.add_paragraph()
        run = p.add_run("语言问题：")
        run.bold = True
        for issue in lang_result.language_issues:
            doc.add_paragraph(
                f"  [{issue.severity.value}] {issue.issue_type.value}: "
                f"「{issue.original_phrase or ''}」→「{issue.suggested_phrase or ''}」 {issue.reason}",
            )

    if fmt_issues:
        _add_format_issues(doc, fmt_issues)

    if lang_result and lang_result.suggestions:
        p = doc.add_paragraph()
        run = p.add_run("修改建议：")
        run.bold = True
        for s in lang_result.suggestions:
            doc.add_paragraph(f"  - {s}")

    if lang_result and lang_result.reasons:
        p = doc.add_paragraph()
        run = p.add_run("修改理由：")
        run.bold = True
        for r in lang_result.reasons:
            doc.add_paragraph(f"  - {r}")

    risk = "low"
    if lang_result:
        risk = lang_result.risk_level.value
    doc.add_paragraph(f"风险等级：{risk}")

    doc.add_paragraph("")


def _add_format_issues(doc: Document, issues: list[FormatIssue]) -> None:
    p = doc.add_paragraph()
    run = p.add_run("格式问题：")
    run.bold = True
    for issue in issues:
        doc.add_paragraph(
            f"  [{issue.severity.value}] {issue.issue_name}: {issue.suggestion}",
        )


def _add_phase8_sections(
    doc: Document,
    global_logic_result: GlobalLogicReviewResult | None,
    strict_critic_result: StrictCriticResult | None,
    risk_calibration_result: RiskCalibrationResult | None,
) -> None:
    has_any = (
        global_logic_result is not None
        or strict_critic_result is not None
        or risk_calibration_result is not None
    )
    if not has_any:
        return

    doc.add_page_break()
    heading = doc.add_heading("结构逻辑与深度审查", level=1)
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER

    if global_logic_result is not None:
        doc.add_heading("全局逻辑审查", level=2)
        doc.add_paragraph(global_logic_result.summary)
        for issue in global_logic_result.issues:
            p = doc.add_paragraph()
            run = p.add_run(f"[{issue.severity.value}] {issue.title}")
            run.bold = True
            doc.add_paragraph(f"  类型: {issue.issue_type}")
            doc.add_paragraph(f"  描述: {issue.description}")
            doc.add_paragraph(f"  建议: {issue.suggestion}")
            doc.add_paragraph("")

    if strict_critic_result is not None:
        doc.add_heading("严格审稿人意见", level=2)
        doc.add_paragraph(strict_critic_result.summary)
        for finding in strict_critic_result.findings:
            p = doc.add_paragraph()
            run = p.add_run(f"[{finding.severity.value}] {finding.title}")
            run.bold = True
            doc.add_paragraph(f"  类型: {finding.finding_type}")
            doc.add_paragraph(f"  批评: {finding.critique}")
            doc.add_paragraph(f"  建议: {finding.recommendation}")
            doc.add_paragraph("")

    if risk_calibration_result is not None:
        doc.add_heading("风险校准摘要", level=2)
        doc.add_paragraph(risk_calibration_result.summary)
        doc.add_paragraph(
            f"高风险: {risk_calibration_result.high_risk_count}，"
            f"严重风险: {risk_calibration_result.critical_risk_count}"
        )
