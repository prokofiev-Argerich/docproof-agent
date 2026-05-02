import re

from app.schemas.document import ParsedParagraph
from app.core.enums import ParagraphType

REFERENCE_HEADING_PATTERNS = re.compile(
    r"^(参考文献|references|bibliography)$", re.IGNORECASE
)

REFERENCE_ENTRY_PATTERN = re.compile(r"^\[\d+\]")

MATH_SYMBOLS = set("=∑∫√αβγδλμσ≤≥≈→±×÷∈∉∀∃∞∂∇")

FIGURE_CAPTION_PATTERN = re.compile(r"^(图\s*\d|Figure\s|Fig\.\s)", re.IGNORECASE)

TABLE_CAPTION_PATTERN = re.compile(r"^(表\s*\d|Table\s)", re.IGNORECASE)

CODE_INDICATORS = re.compile(
    r"(^\s*(import |from |def |class |if __name__|#include|//|/\*)"
    r"|[{};]$"
    r"|\\\\|->|=>|::|&&|\|\|"
    r"|^[a-zA-Z_/\\][\w/\\.]+\.(py|js|ts|java|cpp|h|go|rs|sh|bat)$"
    r"|^\$\s)"
)


def _is_empty(text: str) -> bool:
    return not text or text.isspace()


def _is_formula_by_xml(raw_xml: str) -> bool:
    formula_tags = ["oMath", "oMathPara", "m:oMath", "m:oMathPara"]
    return any(tag in raw_xml for tag in formula_tags)


def _is_heading(style_name: str | None) -> bool:
    if not style_name:
        return False
    lower = style_name.lower()
    return "heading" in lower or "标题" in lower


def _is_figure_caption(text: str) -> bool:
    return bool(FIGURE_CAPTION_PATTERN.match(text.strip()))


def _is_table_caption(text: str) -> bool:
    return bool(TABLE_CAPTION_PATTERN.match(text.strip()))


def _is_reference_entry(text: str) -> bool:
    return bool(REFERENCE_ENTRY_PATTERN.match(text.strip()))


def _is_code_like(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return False
    if CODE_INDICATORS.search(stripped):
        return True
    symbol_count = sum(1 for ch in stripped if ch in MATH_SYMBOLS)
    ratio = symbol_count / len(stripped)
    if len(stripped) < 30 and ratio > 0.3:
        return True
    return False


def classify_paragraphs(
    paragraphs: list[ParsedParagraph],
) -> list[ParsedParagraph]:
    in_reference_section = False

    for para in paragraphs:
        text = para.text
        stripped = text.strip()

        if _is_empty(text):
            para.paragraph_type = ParagraphType.EMPTY
            continue

        if _is_formula_by_xml(para.raw_xml):
            para.paragraph_type = ParagraphType.FORMULA
            para.has_formula = True
            continue

        if _is_heading(para.style_name):
            para.paragraph_type = ParagraphType.HEADING
            if REFERENCE_HEADING_PATTERNS.match(stripped):
                in_reference_section = True
            else:
                in_reference_section = False
            continue

        if _is_figure_caption(stripped):
            para.paragraph_type = ParagraphType.FIGURE_CAPTION
            continue

        if _is_table_caption(stripped):
            para.paragraph_type = ParagraphType.TABLE_CAPTION
            continue

        if in_reference_section or _is_reference_entry(stripped):
            para.paragraph_type = ParagraphType.REFERENCE
            continue

        if _is_code_like(stripped):
            para.paragraph_type = ParagraphType.CODE
            continue

        if len(stripped) > 0:
            para.paragraph_type = ParagraphType.BODY
        else:
            para.paragraph_type = ParagraphType.UNKNOWN

    return paragraphs


_SHOULD_PROCESS_MAP = {
    ParagraphType.BODY: (True, None),
    ParagraphType.HEADING: (False, "heading"),
    ParagraphType.FORMULA: (False, "contains_formula"),
    ParagraphType.FIGURE_CAPTION: (False, "caption"),
    ParagraphType.TABLE_CAPTION: (False, "caption"),
    ParagraphType.REFERENCE: (False, "reference"),
    ParagraphType.CODE: (False, "code_or_symbol_dense"),
    ParagraphType.FOOTNOTE: (False, "footnote"),
    ParagraphType.EMPTY: (False, "empty"),
    ParagraphType.UNKNOWN: (False, "unknown"),
}


def decide_should_process(
    paragraphs: list[ParsedParagraph],
) -> list[ParsedParagraph]:
    for para in paragraphs:
        should, reason = _SHOULD_PROCESS_MAP.get(
            para.paragraph_type, (False, "unknown")
        )
        para.should_process = should
        para.skip_reason = reason
    return paragraphs
