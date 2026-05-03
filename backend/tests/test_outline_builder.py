import pytest

from app.core.enums import ParagraphType
from app.schemas.document import ParsedParagraph
from app.services.outline_builder import _extract_heading_level, build_outline


def _make_para(
    uid: str,
    index: int,
    text: str,
    paragraph_type: ParagraphType,
    style_name: str | None = None,
    should_process: bool = False,
) -> ParsedParagraph:
    return ParsedParagraph(
        uid=uid,
        index=index,
        text=text,
        paragraph_type=paragraph_type,
        style_name=style_name,
        raw_xml="<w:p/>",
        should_process=should_process,
    )


class TestHeadingLevelExtraction:
    def test_heading_1_english(self):
        assert _extract_heading_level("Heading 1") == 1

    def test_heading_2_english(self):
        assert _extract_heading_level("Heading 2") == 2

    def test_heading_3_english(self):
        assert _extract_heading_level("Heading 3") == 3

    def test_heading_no_space(self):
        assert _extract_heading_level("Heading1") == 1

    def test_heading_chinese(self):
        assert _extract_heading_level("标题 1") == 1

    def test_heading_chinese_no_space(self):
        assert _extract_heading_level("标题2") == 2

    def test_heading_lowercase(self):
        assert _extract_heading_level("heading 2") == 2

    def test_heading_none_style(self):
        assert _extract_heading_level(None) == 1

    def test_heading_no_number(self):
        assert _extract_heading_level("Heading") == 1


class TestBuildOutline:
    def test_empty_paragraphs(self):
        outline = build_outline([])
        assert outline.roots == []
        assert outline.heading_count == 0
        assert outline.max_depth == 0

    def test_no_headings(self):
        paras = [
            _make_para("P1", 0, "body text", ParagraphType.BODY, should_process=True),
            _make_para("P2", 1, "more text", ParagraphType.BODY, should_process=True),
        ]
        outline = build_outline(paras)
        assert outline.roots == []
        assert outline.heading_count == 0

    def test_single_chapter(self):
        paras = [
            _make_para("H1", 0, "Chapter 1", ParagraphType.HEADING, "Heading 1"),
            _make_para("P1", 1, "body text", ParagraphType.BODY, should_process=True),
            _make_para("P2", 2, "more text", ParagraphType.BODY, should_process=True),
        ]
        outline = build_outline(paras)
        assert len(outline.roots) == 1
        assert outline.roots[0].text == "Chapter 1"
        assert outline.roots[0].level == 1
        assert outline.roots[0].body_paragraph_uids == ["P1", "P2"]

    def test_two_chapters(self):
        paras = [
            _make_para("H1", 0, "Chapter 1", ParagraphType.HEADING, "Heading 1"),
            _make_para("P1", 1, "body", ParagraphType.BODY, should_process=True),
            _make_para("H2", 2, "Chapter 2", ParagraphType.HEADING, "Heading 1"),
            _make_para("P2", 3, "body", ParagraphType.BODY, should_process=True),
        ]
        outline = build_outline(paras)
        assert len(outline.roots) == 2
        assert outline.roots[0].body_paragraph_uids == ["P1"]
        assert outline.roots[1].body_paragraph_uids == ["P2"]

    def test_nested_sections(self):
        paras = [
            _make_para("H1", 0, "Chapter", ParagraphType.HEADING, "Heading 1"),
            _make_para("H2", 1, "Section", ParagraphType.HEADING, "Heading 2"),
            _make_para("P1", 2, "body", ParagraphType.BODY, should_process=True),
        ]
        outline = build_outline(paras)
        assert len(outline.roots) == 1
        root = outline.roots[0]
        assert len(root.children) == 1
        assert root.children[0].text == "Section"
        assert root.children[0].body_paragraph_uids == ["P1"]
        assert root.body_paragraph_uids == []

    def test_deep_nesting(self):
        paras = [
            _make_para("H1", 0, "Ch", ParagraphType.HEADING, "Heading 1"),
            _make_para("H2", 1, "Sec", ParagraphType.HEADING, "Heading 2"),
            _make_para("H3", 2, "Sub", ParagraphType.HEADING, "Heading 3"),
            _make_para("P1", 3, "body", ParagraphType.BODY, should_process=True),
        ]
        outline = build_outline(paras)
        assert outline.max_depth == 3
        assert outline.heading_count == 3

    def test_non_monotonic_levels(self):
        paras = [
            _make_para("H1", 0, "Ch", ParagraphType.HEADING, "Heading 1"),
            _make_para("H3", 1, "Sub", ParagraphType.HEADING, "Heading 3"),
            _make_para("P1", 2, "body", ParagraphType.BODY, should_process=True),
        ]
        outline = build_outline(paras)
        assert len(outline.roots) == 1
        assert len(outline.roots[0].children) == 1
        assert outline.roots[0].children[0].level == 3

    def test_body_before_first_heading(self):
        paras = [
            _make_para("P0", 0, "orphan", ParagraphType.BODY, should_process=True),
            _make_para("H1", 1, "Ch", ParagraphType.HEADING, "Heading 1"),
            _make_para("P1", 2, "body", ParagraphType.BODY, should_process=True),
        ]
        outline = build_outline(paras)
        assert len(outline.roots) == 1
        assert outline.roots[0].body_paragraph_uids == ["P1"]
        assert paras[0].chapter_title is None

    def test_heading_count(self):
        paras = [
            _make_para("H1", 0, "A", ParagraphType.HEADING, "Heading 1"),
            _make_para("H2", 1, "B", ParagraphType.HEADING, "Heading 2"),
            _make_para("H3", 2, "C", ParagraphType.HEADING, "Heading 1"),
        ]
        outline = build_outline(paras)
        assert outline.heading_count == 3

    def test_chapter_section_title_populated(self):
        paras = [
            _make_para("H1", 0, "Chapter One", ParagraphType.HEADING, "Heading 1"),
            _make_para("H2", 1, "Section A", ParagraphType.HEADING, "Heading 2"),
            _make_para("P1", 2, "body", ParagraphType.BODY, should_process=True),
            _make_para("H1b", 3, "Chapter Two", ParagraphType.HEADING, "Heading 1"),
            _make_para("P2", 4, "body2", ParagraphType.BODY, should_process=True),
        ]
        build_outline(paras)
        assert paras[2].chapter_title == "Chapter One"
        assert paras[2].section_title == "Section A"
        assert paras[4].chapter_title == "Chapter Two"
        assert paras[4].section_title is None

    def test_formula_not_in_body_uids(self):
        paras = [
            _make_para("H1", 0, "Ch", ParagraphType.HEADING, "Heading 1"),
            _make_para("P1", 1, "body", ParagraphType.BODY, should_process=True),
            _make_para("F1", 2, "x=1", ParagraphType.FORMULA),
            _make_para("P2", 3, "body2", ParagraphType.BODY, should_process=True),
        ]
        outline = build_outline(paras)
        assert "F1" not in outline.roots[0].body_paragraph_uids
        assert outline.roots[0].body_paragraph_uids == ["P1", "P2"]

    def test_non_processable_body_not_in_uids(self):
        paras = [
            _make_para("H1", 0, "Ch", ParagraphType.HEADING, "Heading 1"),
            _make_para("P1", 1, "body", ParagraphType.BODY, should_process=False),
        ]
        outline = build_outline(paras)
        assert outline.roots[0].body_paragraph_uids == []
