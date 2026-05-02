import json
import re
from pathlib import Path

from app.schemas.document import ParsedParagraph
from app.schemas.format import FormatIssue
from app.core.enums import ParagraphType, RiskLevel

DEFAULT_TEMPLATE_PATH = str(
    Path(__file__).resolve().parent.parent / "config" / "style_templates" / "academic_cn.json"
)

CN_CHAR_PATTERN = re.compile(r"[一-鿿]")


def _load_template(template_path: str | None = None) -> dict:
    path = template_path or DEFAULT_TEMPLATE_PATH
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _is_cn_text(text: str) -> bool:
    return bool(CN_CHAR_PATTERN.search(text))


def _check_body_format(para: ParsedParagraph, template: dict) -> list[FormatIssue]:
    issues: list[FormatIssue] = []
    expected_size = template.get("body_font_size_pt")
    expected_cn_font = template.get("body_font_cn")
    expected_en_font = template.get("body_font_en")
    expected_spacing = template.get("line_spacing")
    expected_indent_chars = template.get("first_line_indent_chars")

    for run in para.runs:
        if not run.text or not run.text.strip():
            continue

        if run.font_size_pt is not None and expected_size is not None:
            if abs(run.font_size_pt - expected_size) > 0.5:
                issues.append(FormatIssue(
                    paragraph_uid=para.uid,
                    issue_name="body_font_size",
                    actual_value=f"{run.font_size_pt}pt",
                    expected_value=f"{expected_size}pt",
                    severity=RiskLevel.LOW,
                    suggestion=f"正文字号应为 {expected_size}pt",
                ))
                break

        if run.font_name is not None:
            has_cn = _is_cn_text(run.text)
            if has_cn and expected_cn_font:
                if run.font_name != expected_cn_font:
                    issues.append(FormatIssue(
                        paragraph_uid=para.uid,
                        issue_name="body_font_cn",
                        actual_value=run.font_name,
                        expected_value=expected_cn_font,
                        severity=RiskLevel.LOW,
                        suggestion=f"中文正文字体应为 {expected_cn_font}",
                    ))
                    break
            elif not has_cn and expected_en_font:
                if run.font_name != expected_en_font:
                    issues.append(FormatIssue(
                        paragraph_uid=para.uid,
                        issue_name="body_font_en",
                        actual_value=run.font_name,
                        expected_value=expected_en_font,
                        severity=RiskLevel.LOW,
                        suggestion=f"英文正文字体应为 {expected_en_font}",
                    ))
                    break

    pf = para.paragraph_format
    if pf is not None:
        if expected_indent_chars is not None and expected_size is not None:
            expected_indent_pt = expected_indent_chars * expected_size
            if pf.first_line_indent_pt is not None:
                if pf.first_line_indent_pt < expected_indent_pt * 0.5:
                    issues.append(FormatIssue(
                        paragraph_uid=para.uid,
                        issue_name="body_first_line_indent",
                        actual_value=f"{pf.first_line_indent_pt:.1f}pt",
                        expected_value=f"{expected_indent_pt:.1f}pt",
                        severity=RiskLevel.MEDIUM,
                        suggestion=f"正文首行缩进应约为 {expected_indent_chars} 字符（{expected_indent_pt:.1f}pt）",
                    ))
            elif pf.first_line_indent_pt is None and pf.left_indent_pt is None:
                issues.append(FormatIssue(
                    paragraph_uid=para.uid,
                    issue_name="body_first_line_indent_missing",
                    actual_value="无缩进",
                    expected_value=f"{expected_indent_pt:.1f}pt",
                    severity=RiskLevel.MEDIUM,
                    suggestion=f"正文可能缺少首行缩进，应约为 {expected_indent_chars} 字符",
                ))

        if expected_spacing is not None and pf.line_spacing is not None:
            if abs(pf.line_spacing - expected_spacing) > 0.1:
                issues.append(FormatIssue(
                    paragraph_uid=para.uid,
                    issue_name="body_line_spacing",
                    actual_value=f"{pf.line_spacing}",
                    expected_value=f"{expected_spacing}",
                    severity=RiskLevel.LOW,
                    suggestion=f"正文行距应为 {expected_spacing} 倍",
                ))

    return issues


def _check_heading_format(para: ParsedParagraph, template: dict) -> list[FormatIssue]:
    keywords = template.get("heading_style_keywords", [])
    if not para.style_name:
        return [FormatIssue(
            paragraph_uid=para.uid,
            issue_name="heading_style_missing",
            actual_value="无样式",
            expected_value=f"包含 {keywords}",
            severity=RiskLevel.LOW,
            suggestion="标题段落缺少样式名称，建议使用 Word 内置标题样式",
        )]

    lower = para.style_name.lower()
    matched = any(kw.lower() in lower for kw in keywords)
    if not matched:
        return [FormatIssue(
            paragraph_uid=para.uid,
            issue_name="heading_style_mismatch",
            actual_value=para.style_name,
            expected_value=f"包含 {keywords}",
            severity=RiskLevel.MEDIUM,
            suggestion="标题段落的样式名称不包含标题关键词，建议使用 Word 内置标题样式",
        )]
    return []


def _check_figure_caption(para: ParsedParagraph, template: dict) -> list[FormatIssue]:
    patterns = template.get("figure_caption_patterns", [])
    text = para.text.strip()
    for pat in patterns:
        if re.match(pat, text):
            return []
    return [FormatIssue(
        paragraph_uid=para.uid,
        issue_name="figure_caption_format",
        actual_value=text[:50],
        expected_value="匹配图题格式（如 图 1、Figure 1、Fig.）",
        severity=RiskLevel.LOW,
        suggestion='图题格式不规范，建议以「图 X」或「Figure X」开头',
    )]


def _check_table_caption(para: ParsedParagraph, template: dict) -> list[FormatIssue]:
    patterns = template.get("table_caption_patterns", [])
    text = para.text.strip()
    for pat in patterns:
        if re.match(pat, text):
            return []
    return [FormatIssue(
        paragraph_uid=para.uid,
        issue_name="table_caption_format",
        actual_value=text[:50],
        expected_value="匹配表题格式（如 表 1、Table 1）",
        severity=RiskLevel.LOW,
        suggestion='表题格式不规范，建议以「表 X」或「Table X」开头',
    )]


REF_NUM_PATTERN = re.compile(r"^\[(\d+)\]")


def _check_references(paragraphs: list[ParsedParagraph]) -> list[FormatIssue]:
    issues: list[FormatIssue] = []
    ref_paras = [
        p for p in paragraphs if p.paragraph_type == ParagraphType.REFERENCE
    ]

    prev_num = 0
    for para in ref_paras:
        m = REF_NUM_PATTERN.match(para.text.strip())
        if not m:
            continue
        num = int(m.group(1))
        if prev_num > 0 and num != prev_num + 1:
            issues.append(FormatIssue(
                paragraph_uid=para.uid,
                issue_name="reference_numbering_gap",
                actual_value=f"[{num}]",
                expected_value=f"[{prev_num + 1}]",
                severity=RiskLevel.MEDIUM,
                suggestion=f"参考文献编号不连续，期望 [{prev_num + 1}] 但实际为 [{num}]",
            ))
        prev_num = num

    return issues


def run_format_checks(
    paragraphs: list[ParsedParagraph],
    template_path: str | None = None,
) -> list[FormatIssue]:
    template = _load_template(template_path)
    issues: list[FormatIssue] = []

    for para in paragraphs:
        if para.paragraph_type == ParagraphType.BODY:
            issues.extend(_check_body_format(para, template))
        elif para.paragraph_type == ParagraphType.HEADING:
            issues.extend(_check_heading_format(para, template))
        elif para.paragraph_type == ParagraphType.FIGURE_CAPTION:
            issues.extend(_check_figure_caption(para, template))
        elif para.paragraph_type == ParagraphType.TABLE_CAPTION:
            issues.extend(_check_table_caption(para, template))
        elif para.paragraph_type == ParagraphType.FORMULA:
            pass

    issues.extend(_check_references(paragraphs))

    return issues
