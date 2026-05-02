import re
from pathlib import Path

from docx import Document
from lxml import etree

from app.schemas.document import ParsedParagraph, RunInfo, ParagraphFormatInfo
from app.core.enums import ParagraphType


def _extract_raw_xml(paragraph) -> str:
    return etree.tostring(paragraph._element, encoding="unicode")


def _detect_formula(raw_xml: str) -> bool:
    formula_tags = ["oMath", "oMathPara", "m:oMath", "m:oMathPara"]
    return any(tag in raw_xml for tag in formula_tags)


def _detect_image(raw_xml: str) -> bool:
    image_markers = ["<a:blip", "wp:inline", "wp:anchor", "<v:imagedata"]
    return any(m in raw_xml for m in image_markers)


def _detect_table_in_paragraph(raw_xml: str) -> bool:
    return "<w:tbl" in raw_xml


def _extract_runs(paragraph) -> list[RunInfo]:
    runs = []
    for run in paragraph.runs:
        font = run.font
        font_size_pt = None
        if font.size is not None:
            font_size_pt = font.size.pt

        runs.append(RunInfo(
            text=run.text,
            font_name=font.name,
            font_size_pt=font_size_pt,
            bold=font.bold,
            italic=font.italic,
        ))
    return runs


def _extract_paragraph_format(paragraph) -> ParagraphFormatInfo | None:
    pf = paragraph.paragraph_format
    if pf is None:
        return None

    alignment = None
    if pf.alignment is not None:
        alignment = str(pf.alignment)

    first_line_indent_pt = None
    if pf.first_line_indent is not None:
        first_line_indent_pt = pf.first_line_indent.pt

    left_indent_pt = None
    if pf.left_indent is not None:
        left_indent_pt = pf.left_indent.pt

    right_indent_pt = None
    if pf.right_indent is not None:
        right_indent_pt = pf.right_indent.pt

    line_spacing = None
    if pf.line_spacing is not None:
        try:
            line_spacing = float(pf.line_spacing)
        except TypeError:
            line_spacing = pf.line_spacing.pt if hasattr(pf.line_spacing, "pt") else None

    space_before_pt = None
    if pf.space_before is not None:
        space_before_pt = pf.space_before.pt

    space_after_pt = None
    if pf.space_after is not None:
        space_after_pt = pf.space_after.pt

    return ParagraphFormatInfo(
        alignment=alignment,
        first_line_indent_pt=first_line_indent_pt,
        left_indent_pt=left_indent_pt,
        right_indent_pt=right_indent_pt,
        line_spacing=line_spacing,
        space_before_pt=space_before_pt,
        space_after_pt=space_after_pt,
    )


def parse_docx(file_path: str) -> list[ParsedParagraph]:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    if not path.suffix.lower() == ".docx":
        raise ValueError(f"Not a .docx file: {file_path}")

    doc = Document(file_path)
    paragraphs: list[ParsedParagraph] = []

    for i, para in enumerate(doc.paragraphs):
        uid = f"P{i + 1:06d}"
        text = para.text
        style_name = para.style.name if para.style else None
        raw_xml = _extract_raw_xml(para)

        has_formula = _detect_formula(raw_xml)
        has_image = _detect_image(raw_xml)
        has_table = _detect_table_in_paragraph(raw_xml)

        runs = _extract_runs(para)
        paragraph_format = _extract_paragraph_format(para)

        parsed = ParsedParagraph(
            uid=uid,
            index=i,
            text=text,
            style_name=style_name,
            raw_xml=raw_xml,
            has_formula=has_formula,
            has_image=has_image,
            has_table=has_table,
            runs=runs,
            paragraph_format=paragraph_format,
        )
        paragraphs.append(parsed)

    return paragraphs
