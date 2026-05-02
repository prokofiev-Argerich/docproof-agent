import pytest

from app.schemas.document import ParsedParagraph, RunInfo, ParagraphFormatInfo
from app.schemas.format import FormatIssue
from app.core.enums import ParagraphType, RiskLevel
from app.services.format_rule_engine import run_format_checks


def _make_para(
    index: int = 0,
    text: str = "",
    style_name: str | None = "Normal",
    raw_xml: str = "<w:p/>",
    paragraph_type: ParagraphType = ParagraphType.BODY,
    runs: list[RunInfo] | None = None,
    paragraph_format: ParagraphFormatInfo | None = None,
) -> ParsedParagraph:
    return ParsedParagraph(
        uid=f"P{index + 1:06d}",
        index=index,
        text=text,
        style_name=style_name,
        raw_xml=raw_xml,
        paragraph_type=paragraph_type,
        runs=runs or [],
        paragraph_format=paragraph_format,
    )


class TestBodyIndent:
    def test_missing_indent_generates_issue(self):
        para = _make_para(
            text="这是一段正文。",
            paragraph_format=ParagraphFormatInfo(
                first_line_indent_pt=None,
                left_indent_pt=None,
            ),
        )
        issues = run_format_checks([para])
        indent_issues = [i for i in issues if "indent" in i.issue_name]
        assert len(indent_issues) == 1
        assert indent_issues[0].severity == RiskLevel.MEDIUM

    def test_small_indent_generates_issue(self):
        para = _make_para(
            text="这是一段正文。",
            paragraph_format=ParagraphFormatInfo(
                first_line_indent_pt=5.0,
            ),
        )
        issues = run_format_checks([para])
        indent_issues = [i for i in issues if "indent" in i.issue_name]
        assert len(indent_issues) == 1

    def test_correct_indent_no_issue(self):
        para = _make_para(
            text="这是一段正文。",
            paragraph_format=ParagraphFormatInfo(
                first_line_indent_pt=24.0,
            ),
        )
        issues = run_format_checks([para])
        indent_issues = [i for i in issues if "indent" in i.issue_name]
        assert len(indent_issues) == 0


class TestBodyNullFields:
    def test_null_format_no_issue(self):
        para = _make_para(
            text="这是一段正文。",
            paragraph_format=None,
        )
        issues = run_format_checks([para])
        assert len(issues) == 0

    def test_null_runs_no_issue(self):
        para = _make_para(
            text="这是一段正文。",
            runs=[],
        )
        issues = run_format_checks([para])
        indent_issues = [i for i in issues if "font" in i.issue_name]
        assert len(indent_issues) == 0

    def test_run_with_null_font_no_issue(self):
        para = _make_para(
            text="这是一段正文。",
            runs=[RunInfo(text="这是一段正文。", font_name=None, font_size_pt=None)],
        )
        issues = run_format_checks([para])
        font_issues = [i for i in issues if "font" in i.issue_name]
        assert len(font_issues) == 0


class TestHeadingStyle:
    def test_heading_with_correct_style_no_issue(self):
        para = _make_para(
            text="第一章 绪论",
            style_name="Heading 1",
            paragraph_type=ParagraphType.HEADING,
        )
        issues = run_format_checks([para])
        heading_issues = [i for i in issues if "heading" in i.issue_name]
        assert len(heading_issues) == 0

    def test_heading_with_chinese_style_no_issue(self):
        para = _make_para(
            text="第一章 绪论",
            style_name="标题 1",
            paragraph_type=ParagraphType.HEADING,
        )
        issues = run_format_checks([para])
        heading_issues = [i for i in issues if "heading" in i.issue_name]
        assert len(heading_issues) == 0

    def test_heading_with_wrong_style_generates_issue(self):
        para = _make_para(
            text="第一章 绪论",
            style_name="Normal",
            paragraph_type=ParagraphType.HEADING,
        )
        issues = run_format_checks([para])
        heading_issues = [i for i in issues if "heading" in i.issue_name]
        assert len(heading_issues) == 1

    def test_heading_with_no_style_generates_issue(self):
        para = _make_para(
            text="第一章 绪论",
            style_name=None,
            paragraph_type=ParagraphType.HEADING,
        )
        issues = run_format_checks([para])
        heading_issues = [i for i in issues if "heading" in i.issue_name]
        assert len(heading_issues) == 1


class TestFigureCaption:
    def test_correct_chinese_caption_no_issue(self):
        para = _make_para(
            text="图 1 系统架构图",
            paragraph_type=ParagraphType.FIGURE_CAPTION,
        )
        issues = run_format_checks([para])
        caption_issues = [i for i in issues if "figure_caption" in i.issue_name]
        assert len(caption_issues) == 0

    def test_correct_english_caption_no_issue(self):
        para = _make_para(
            text="Figure 1 System architecture",
            paragraph_type=ParagraphType.FIGURE_CAPTION,
        )
        issues = run_format_checks([para])
        caption_issues = [i for i in issues if "figure_caption" in i.issue_name]
        assert len(caption_issues) == 0

    def test_bad_caption_generates_issue(self):
        para = _make_para(
            text="系统架构图",
            paragraph_type=ParagraphType.FIGURE_CAPTION,
        )
        issues = run_format_checks([para])
        caption_issues = [i for i in issues if "figure_caption" in i.issue_name]
        assert len(caption_issues) == 1


class TestTableCaption:
    def test_correct_chinese_caption_no_issue(self):
        para = _make_para(
            text="表 1 实验结果",
            paragraph_type=ParagraphType.TABLE_CAPTION,
        )
        issues = run_format_checks([para])
        caption_issues = [i for i in issues if "table_caption" in i.issue_name]
        assert len(caption_issues) == 0

    def test_correct_english_caption_no_issue(self):
        para = _make_para(
            text="Table 1 Comparison",
            paragraph_type=ParagraphType.TABLE_CAPTION,
        )
        issues = run_format_checks([para])
        caption_issues = [i for i in issues if "table_caption" in i.issue_name]
        assert len(caption_issues) == 0

    def test_bad_caption_generates_issue(self):
        para = _make_para(
            text="实验结果",
            paragraph_type=ParagraphType.TABLE_CAPTION,
        )
        issues = run_format_checks([para])
        caption_issues = [i for i in issues if "table_caption" in i.issue_name]
        assert len(caption_issues) == 1


class TestReferenceNumbering:
    def test_continuous_numbering_no_issue(self):
        refs = [
            _make_para(index=0, text="[1] Smith J. 2020.", paragraph_type=ParagraphType.REFERENCE),
            _make_para(index=1, text="[2] Wang L. 2021.", paragraph_type=ParagraphType.REFERENCE),
            _make_para(index=2, text="[3] Zhang H. 2022.", paragraph_type=ParagraphType.REFERENCE),
        ]
        issues = run_format_checks(refs)
        ref_issues = [i for i in issues if "reference" in i.issue_name]
        assert len(ref_issues) == 0

    def test_gap_generates_issue(self):
        refs = [
            _make_para(index=0, text="[1] Smith J. 2020.", paragraph_type=ParagraphType.REFERENCE),
            _make_para(index=1, text="[3] Zhang H. 2022.", paragraph_type=ParagraphType.REFERENCE),
        ]
        issues = run_format_checks(refs)
        ref_issues = [i for i in issues if "reference" in i.issue_name]
        assert len(ref_issues) == 1
        assert ref_issues[0].severity == RiskLevel.MEDIUM
        assert "[2]" in ref_issues[0].expected_value


class TestFormulaSkip:
    def test_formula_no_content_issue(self):
        para = _make_para(
            text="x = y + z",
            raw_xml="<w:p><m:oMath>x=y+z</m:oMath></w:p>",
            paragraph_type=ParagraphType.FORMULA,
        )
        issues = run_format_checks([para])
        assert len(issues) == 0
