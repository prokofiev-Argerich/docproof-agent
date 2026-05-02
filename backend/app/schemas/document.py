from pydantic import BaseModel, Field

from app.core.enums import ParagraphType


class RunInfo(BaseModel):
    text: str
    font_name: str | None = None
    font_size_pt: float | None = None
    bold: bool | None = None
    italic: bool | None = None


class ParagraphFormatInfo(BaseModel):
    alignment: str | None = None
    first_line_indent_pt: float | None = None
    left_indent_pt: float | None = None
    right_indent_pt: float | None = None
    line_spacing: float | None = None
    space_before_pt: float | None = None
    space_after_pt: float | None = None


class ParsedParagraph(BaseModel):
    uid: str
    index: int
    text: str
    style_name: str | None = None
    paragraph_type: ParagraphType = ParagraphType.UNKNOWN

    raw_xml: str

    has_formula: bool = False
    has_image: bool = False
    has_table: bool = False

    should_process: bool = False
    skip_reason: str | None = None

    chapter_title: str | None = None
    section_title: str | None = None

    runs: list[RunInfo] = Field(default_factory=list)
    paragraph_format: ParagraphFormatInfo | None = None
