import shutil
from pathlib import Path

from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

from app.core.enums import ParagraphType
from app.schemas.document import ParsedParagraph
from app.schemas.format import FormatIssue
from app.schemas.review import LanguageReviewResult


def generate_review_docx(
    original_file_path: str,
    output_dir: str,
    safe_original_name: str,
    paragraphs: list[ParsedParagraph],
    format_issues: list[FormatIssue],
    language_results: list[LanguageReviewResult],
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
        doc.save(output_path)
        return output_path

    if "global" in fmt_map:
        _add_global_format_section(doc, fmt_map["global"])

    for para in paragraphs:
        uid = para.uid
        if uid not in relevant_uids:
            continue

        lang_result = lang_map.get(uid)
        fmt_issues = fmt_map.get(uid, [])

        has_lang = lang_result is not None and (
            lang_result.need_revision or lang_result.language_issues
        )
        has_fmt = bool(fmt_issues)

        if not has_lang and not has_fmt:
            continue

        _add_paragraph_section(doc, para, lang_result, fmt_issues)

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
        rev_text = lang_result.revised_text[:200] + "..." if len(lang_result.revised_text) > 200 else lang_result.revised_text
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
