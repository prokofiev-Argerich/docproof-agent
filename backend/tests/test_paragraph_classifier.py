import pytest

from app.schemas.document import ParsedParagraph, RunInfo, ParagraphFormatInfo
from app.core.enums import ParagraphType
from app.services.paragraph_classifier import (
    classify_paragraphs,
    decide_should_process,
)


def _make_para(
    index: int = 0,
    text: str = "",
    style_name: str | None = "Normal",
    raw_xml: str = "<w:p/>",
    has_formula: bool = False,
) -> ParsedParagraph:
    return ParsedParagraph(
        uid=f"P{index + 1:06d}",
        index=index,
        text=text,
        style_name=style_name,
        raw_xml=raw_xml,
        has_formula=has_formula,
    )


class TestClassifyEmpty:
    def test_empty_string(self):
        p = _make_para(text="")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.EMPTY

    def test_whitespace_only(self):
        p = _make_para(text="   \t  ")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.EMPTY


class TestClassifyFormula:
    def test_omath_in_xml(self):
        p = _make_para(text="x=1", raw_xml="<w:p><m:oMath>x=1</m:oMath></w:p>")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.FORMULA
        assert p.has_formula is True

    def test_omathpara_in_xml(self):
        p = _make_para(text="y=2", raw_xml="<w:p><m:oMathPara>y</m:oMathPara></w:p>")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.FORMULA

    def test_omath_without_namespace(self):
        p = _make_para(text="z", raw_xml="<w:p><oMath>z</oMath></w:p>")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.FORMULA

    def test_omathpara_without_namespace(self):
        p = _make_para(text="w", raw_xml="<w:p><oMathPara>w</oMathPara></w:p>")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.FORMULA


class TestClassifyHeading:
    def test_heading_style(self):
        p = _make_para(text="Introduction", style_name="Heading 1")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.HEADING

    def test_chinese_heading_style(self):
        p = _make_para(text="第一章 绪论", style_name="标题 1")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.HEADING

    def test_heading_case_insensitive(self):
        p = _make_para(text="Methods", style_name="heading 2")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.HEADING


class TestClassifyFigureCaption:
    def test_chinese_figure(self):
        p = _make_para(text="图 1 系统架构图")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.FIGURE_CAPTION

    def test_english_figure(self):
        p = _make_para(text="Figure 1. System architecture")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.FIGURE_CAPTION

    def test_fig_abbreviation(self):
        p = _make_para(text="Fig. 3 Results")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.FIGURE_CAPTION


class TestClassifyTableCaption:
    def test_chinese_table(self):
        p = _make_para(text="表 1 实验结果")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.TABLE_CAPTION

    def test_english_table(self):
        p = _make_para(text="Table 2. Comparison of methods")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.TABLE_CAPTION


class TestClassifyReference:
    def test_reference_entry(self):
        p = _make_para(text="[1] Smith J. A study on AI. 2023.")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.REFERENCE

    def test_reference_section_context(self):
        heading = _make_para(index=0, text="参考文献", style_name="Heading 1")
        ref1 = _make_para(index=1, text="Some reference without bracket format")
        classify_paragraphs([heading, ref1])
        assert heading.paragraph_type == ParagraphType.HEADING
        assert ref1.paragraph_type == ParagraphType.REFERENCE

    def test_reference_section_ends_at_next_heading(self):
        heading_ref = _make_para(index=0, text="参考文献", style_name="Heading 1")
        ref1 = _make_para(index=1, text="A reference item")
        heading_next = _make_para(index=2, text="附录", style_name="Heading 1")
        body = _make_para(index=3, text="这是附录的正文内容，描述了实验的详细过程。")
        classify_paragraphs([heading_ref, ref1, heading_next, body])
        assert ref1.paragraph_type == ParagraphType.REFERENCE
        assert heading_next.paragraph_type == ParagraphType.HEADING
        assert body.paragraph_type == ParagraphType.BODY


class TestClassifyCode:
    def test_import_statement(self):
        p = _make_para(text="import numpy as np")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.CODE

    def test_file_path(self):
        p = _make_para(text="backend/app/services/document_parser.py")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.CODE

    def test_high_symbol_density(self):
        p = _make_para(text="α+β=γ→δ≈σ∑∫√")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.CODE


class TestClassifyBody:
    def test_normal_chinese_text(self):
        p = _make_para(text="本文提出了一种基于深度学习的文本分类方法，该方法在多个数据集上取得了较好的效果。")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.BODY

    def test_normal_english_text(self):
        p = _make_para(text="This paper proposes a novel approach to document classification using transformer models.")
        classify_paragraphs([p])
        assert p.paragraph_type == ParagraphType.BODY


class TestShouldProcess:
    def test_body_should_process(self):
        p = _make_para(text="正文段落内容。")
        classify_paragraphs([p])
        decide_should_process([p])
        assert p.paragraph_type == ParagraphType.BODY
        assert p.should_process is True
        assert p.skip_reason is None

    def test_formula_skip(self):
        p = _make_para(text="x=1", raw_xml="<w:p><m:oMath>x</m:oMath></w:p>")
        classify_paragraphs([p])
        decide_should_process([p])
        assert p.should_process is False
        assert p.skip_reason == "contains_formula"

    def test_heading_skip(self):
        p = _make_para(text="Introduction", style_name="Heading 1")
        classify_paragraphs([p])
        decide_should_process([p])
        assert p.should_process is False
        assert p.skip_reason == "heading"

    def test_reference_skip(self):
        p = _make_para(text="[1] Smith J. 2023.")
        classify_paragraphs([p])
        decide_should_process([p])
        assert p.should_process is False
        assert p.skip_reason == "reference"

    def test_code_skip(self):
        p = _make_para(text="import os")
        classify_paragraphs([p])
        decide_should_process([p])
        assert p.should_process is False
        assert p.skip_reason == "code_or_symbol_dense"

    def test_empty_skip(self):
        p = _make_para(text="")
        classify_paragraphs([p])
        decide_should_process([p])
        assert p.should_process is False
        assert p.skip_reason == "empty"

    def test_figure_caption_skip(self):
        p = _make_para(text="图 1 系统架构")
        classify_paragraphs([p])
        decide_should_process([p])
        assert p.should_process is False
        assert p.skip_reason == "caption"

    def test_table_caption_skip(self):
        p = _make_para(text="表 1 实验结果")
        classify_paragraphs([p])
        decide_should_process([p])
        assert p.should_process is False
        assert p.skip_reason == "caption"

    def test_unknown_skip(self):
        p = _make_para(text="some text")
        p.paragraph_type = ParagraphType.UNKNOWN
        decide_should_process([p])
        assert p.should_process is False
        assert p.skip_reason == "unknown"
