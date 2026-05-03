import os
import hashlib

import pytest
from docx import Document
from openpyxl import load_workbook

from app.core.enums import LanguageIssueType, ParagraphType, RiskLevel
from app.schemas.document import ParsedParagraph
from app.schemas.format import FormatIssue
from app.schemas.logic import (
    GlobalLogicReviewResult,
    LogicIssue,
    RiskCalibrationResult,
    StrictCriticFinding,
    StrictCriticResult,
)
from app.schemas.review import LanguageIssue, LanguageReviewResult
from app.services.output.review_docx_generator import generate_review_docx
from app.services.output.review_table_generator import generate_review_table_xlsx
from app.services.output.html_report_generator import generate_html_report


def _make_para(uid, index, text, ptype=ParagraphType.BODY, should_process=True, has_formula=False):
    return ParsedParagraph(
        uid=uid,
        index=index,
        text=text,
        raw_xml="<w:p/>",
        paragraph_type=ptype,
        should_process=should_process,
        skip_reason=None if should_process else "skipped",
        has_formula=has_formula,
    )


def _make_lang_result(uid, text, need_revision=False, revised=None, issues=None):
    return LanguageReviewResult(
        paragraph_uid=uid,
        status="success",
        need_revision=need_revision,
        original_text=text,
        revised_text=revised,
        language_issues=issues or [],
        risk_level=RiskLevel.HIGH if need_revision else RiskLevel.LOW,
    )


def _make_format_issue(uid, name="body_font_size"):
    return FormatIssue(
        paragraph_uid=uid,
        issue_name=name,
        actual_value="10pt",
        expected_value="12pt",
        severity=RiskLevel.LOW,
        suggestion="字号应为 12pt",
    )


@pytest.fixture
def sample_docx(tmp_path):
    doc = Document()
    doc.add_paragraph("第一段正文。")
    doc.add_paragraph("第二段正文。")
    path = str(tmp_path / "orig.docx")
    doc.save(path)
    return path


@pytest.fixture
def output_dir(tmp_path):
    d = str(tmp_path / "output")
    os.makedirs(d, exist_ok=True)
    return d


@pytest.fixture
def paragraphs():
    return [
        _make_para("P000001", 0, "这个东西能够完全解决该问题。"),
        _make_para("P000002", 1, "本文提出了一种方法。"),
        _make_para("P000003", 2, "", ParagraphType.EMPTY, False),
        _make_para("P000004", 3, "E=mc^2", ParagraphType.FORMULA, False, True),
    ]


@pytest.fixture
def lang_results():
    return [
        _make_lang_result(
            "P000001",
            "这个东西能够完全解决该问题。",
            need_revision=True,
            revised="该方法能够在一定程度上缓解该问题。",
            issues=[
                LanguageIssue(
                    issue_type=LanguageIssueType.COLLOQUIAL_EXPRESSION,
                    original_phrase="这个东西",
                    suggested_phrase="该方法",
                    reason="口语化",
                    severity=RiskLevel.MEDIUM,
                ),
            ],
        ),
        _make_lang_result("P000002", "本文提出了一种方法。"),
    ]


@pytest.fixture
def format_issues():
    return [_make_format_issue("P000001")]


@pytest.fixture
def stats():
    return {
        "total_paragraphs": 4,
        "processable_paragraphs": 2,
        "skipped_paragraphs": 2,
        "format_issue_count": 1,
        "language_result_count": 2,
        "need_revision_count": 1,
        "output_files": [],
    }


class TestReviewDocxGenerator:
    def test_original_not_modified(self, sample_docx, output_dir, paragraphs, format_issues, lang_results):
        with open(sample_docx, "rb") as f:
            hash_before = hashlib.md5(f.read()).hexdigest()

        generate_review_docx(sample_docx, output_dir, "orig", paragraphs, format_issues, lang_results)

        with open(sample_docx, "rb") as f:
            hash_after = hashlib.md5(f.read()).hexdigest()

        assert hash_before == hash_after

    def test_output_file_created(self, sample_docx, output_dir, paragraphs, format_issues, lang_results):
        path = generate_review_docx(sample_docx, output_dir, "orig", paragraphs, format_issues, lang_results)
        assert os.path.isfile(path)
        assert path.endswith("orig_AI_review.docx")

    def test_appendix_heading_exists(self, sample_docx, output_dir, paragraphs, format_issues, lang_results):
        path = generate_review_docx(sample_docx, output_dir, "orig", paragraphs, format_issues, lang_results)
        doc = Document(path)
        texts = [p.text for p in doc.paragraphs]
        assert any("AI 审校建议附录" in t for t in texts)

    def test_formula_paragraph_skipped_note(self, sample_docx, output_dir, paragraphs, lang_results):
        fmt = [_make_format_issue("P000004")]
        generate_review_docx(sample_docx, output_dir, "orig", paragraphs, fmt, lang_results)

    def test_no_issues_message(self, sample_docx, output_dir):
        paras = [_make_para("P000001", 0, "正常段落。")]
        path = generate_review_docx(sample_docx, output_dir, "orig", paras, [], [])
        doc = Document(path)
        texts = [p.text for p in doc.paragraphs]
        assert any("未发现" in t for t in texts)


class TestReviewTableGenerator:
    def test_output_file_created(self, output_dir, paragraphs, format_issues, lang_results):
        path = generate_review_table_xlsx(output_dir, "orig", paragraphs, format_issues, lang_results)
        assert os.path.isfile(path)
        assert path.endswith("orig_AI_review_table.xlsx")

    def test_headers_present(self, output_dir, paragraphs, format_issues, lang_results):
        path = generate_review_table_xlsx(output_dir, "orig", paragraphs, format_issues, lang_results)
        wb = load_workbook(path)
        ws = wb.active
        headers = [cell.value for cell in ws[1]]
        assert "段落ID" in headers
        assert "原文" in headers
        assert "修改后" in headers
        assert "风险等级" in headers

    def test_row_count_matches_processable(self, output_dir, paragraphs, format_issues, lang_results):
        path = generate_review_table_xlsx(output_dir, "orig", paragraphs, format_issues, lang_results)
        wb = load_workbook(path)
        ws = wb.active
        row_count = ws.max_row - 1
        processable = sum(1 for p in paragraphs if p.should_process)
        assert row_count == processable

    def test_paragraph_uid_in_rows(self, output_dir, paragraphs, format_issues, lang_results):
        path = generate_review_table_xlsx(output_dir, "orig", paragraphs, format_issues, lang_results)
        wb = load_workbook(path)
        ws = wb.active
        uids = [ws.cell(row=r, column=1).value for r in range(2, ws.max_row + 1)]
        assert "P000001" in uids
        assert "P000002" in uids


class TestHtmlReportGenerator:
    def test_output_file_created(self, output_dir, paragraphs, format_issues, lang_results, stats):
        path = generate_html_report(output_dir, "orig", paragraphs, format_issues, lang_results, stats)
        assert os.path.isfile(path)
        assert path.endswith("orig_AI_report.html")

    def test_utf8_encoding(self, output_dir, paragraphs, format_issues, lang_results, stats):
        path = generate_html_report(output_dir, "orig", paragraphs, format_issues, lang_results, stats)
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        assert 'charset="UTF-8"' in content or "charset=UTF-8" in content

    def test_stats_in_html(self, output_dir, paragraphs, format_issues, lang_results, stats):
        path = generate_html_report(output_dir, "orig", paragraphs, format_issues, lang_results, stats)
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        assert "总段落数" in content
        assert "可处理段落数" in content
        assert "跳过段落数" in content
        assert "格式问题数量" in content
        assert "语言审校结果数量" in content

    def test_risk_level_table(self, output_dir, paragraphs, format_issues, lang_results, stats):
        path = generate_html_report(output_dir, "orig", paragraphs, format_issues, lang_results, stats)
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        assert "风险等级" in content

    def test_formula_count_shown(self, output_dir, paragraphs, format_issues, lang_results, stats):
        path = generate_html_report(output_dir, "orig", paragraphs, format_issues, lang_results, stats)
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        assert "公式段数量" in content


class TestSafeOriginalName:
    def test_special_chars_in_name(self, sample_docx, output_dir, paragraphs, format_issues, lang_results):
        path = generate_review_docx(sample_docx, output_dir, "my_paper_v2", paragraphs, format_issues, lang_results)
        assert "my_paper_v2_AI_review.docx" in path

    def test_chinese_name(self, sample_docx, output_dir, paragraphs, format_issues, lang_results):
        path = generate_review_docx(sample_docx, output_dir, "毕业论文", paragraphs, format_issues, lang_results)
        assert "毕业论文_AI_review.docx" in path


def _make_phase8_fixtures():
    logic_result = GlobalLogicReviewResult(
        status="success",
        issues=[
            LogicIssue(
                issue_type="contradiction",
                title="前后矛盾",
                description="第一段和第三段存在矛盾",
                suggestion="统一表述",
                severity=RiskLevel.HIGH,
            ),
        ],
        summary="发现1个逻辑问题",
    )
    critic_result = StrictCriticResult(
        status="success",
        findings=[
            StrictCriticFinding(
                finding_type="weak_evidence",
                title="证据不足",
                critique="缺乏实验数据支撑",
                recommendation="补充实验结果",
                severity=RiskLevel.MEDIUM,
            ),
        ],
        summary="发现1个审稿意见",
    )
    calibration_result = RiskCalibrationResult(
        status="success",
        calibrated_issues=[
            LogicIssue(
                issue_type="contradiction",
                title="前后矛盾",
                description="第一段和第三段存在矛盾",
                suggestion="统一表述",
                severity=RiskLevel.HIGH,
            ),
        ],
        calibrated_findings=[
            StrictCriticFinding(
                finding_type="weak_evidence",
                title="证据不足",
                critique="缺乏实验数据支撑",
                recommendation="补充实验结果",
                severity=RiskLevel.MEDIUM,
            ),
        ],
        high_risk_count=1,
        critical_risk_count=0,
        summary="校准完成：高风险1个",
    )
    return logic_result, critic_result, calibration_result


class TestPhase8DocxGenerator:
    def test_phase8_sections_in_docx(self, sample_docx, output_dir, paragraphs, format_issues, lang_results):
        logic, critic, calibration = _make_phase8_fixtures()
        path = generate_review_docx(
            sample_docx, output_dir, "orig", paragraphs, format_issues, lang_results,
            global_logic_result=logic,
            strict_critic_result=critic,
            risk_calibration_result=calibration,
        )
        doc = Document(path)
        texts = [p.text for p in doc.paragraphs]
        full_text = "\n".join(texts)
        assert "结构逻辑与深度审查" in full_text
        assert "全局逻辑审查" in full_text
        assert "严格审稿人意见" in full_text
        assert "风险校准摘要" in full_text

    def test_no_phase8_when_none(self, sample_docx, output_dir, paragraphs, format_issues, lang_results):
        path = generate_review_docx(
            sample_docx, output_dir, "orig", paragraphs, format_issues, lang_results,
        )
        doc = Document(path)
        texts = "\n".join(p.text for p in doc.paragraphs)
        assert "结构逻辑与深度审查" not in texts


class TestPhase8XlsxGenerator:
    def test_phase8_sheet_created(self, output_dir, paragraphs, format_issues, lang_results):
        logic, critic, calibration = _make_phase8_fixtures()
        path = generate_review_table_xlsx(
            output_dir, "orig", paragraphs, format_issues, lang_results,
            global_logic_result=logic,
            strict_critic_result=critic,
            risk_calibration_result=calibration,
        )
        wb = load_workbook(path)
        assert "逻辑审查与风险校准" in wb.sheetnames

    def test_phase8_sheet_has_data(self, output_dir, paragraphs, format_issues, lang_results):
        logic, critic, calibration = _make_phase8_fixtures()
        path = generate_review_table_xlsx(
            output_dir, "orig", paragraphs, format_issues, lang_results,
            global_logic_result=logic,
            strict_critic_result=critic,
            risk_calibration_result=calibration,
        )
        wb = load_workbook(path)
        ws = wb["逻辑审查与风险校准"]
        assert ws.max_row > 1
        sources = [ws.cell(row=r, column=1).value for r in range(2, ws.max_row + 1)]
        assert "全局逻辑审查" in sources
        assert "严格审稿人" in sources

    def test_no_phase8_sheet_when_none(self, output_dir, paragraphs, format_issues, lang_results):
        path = generate_review_table_xlsx(
            output_dir, "orig", paragraphs, format_issues, lang_results,
        )
        wb = load_workbook(path)
        assert len(wb.sheetnames) == 1


class TestPhase8HtmlGenerator:
    def test_phase8_sections_in_html(self, output_dir, paragraphs, format_issues, lang_results, stats):
        logic, critic, calibration = _make_phase8_fixtures()
        path = generate_html_report(
            output_dir, "orig", paragraphs, format_issues, lang_results, stats,
            global_logic_result=logic,
            strict_critic_result=critic,
            risk_calibration_result=calibration,
        )
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        assert "结构逻辑审查" in content
        assert "严格审稿人意见" in content
        assert "风险校准摘要" in content

    def test_no_phase8_in_html_when_none(self, output_dir, paragraphs, format_issues, lang_results, stats):
        path = generate_html_report(
            output_dir, "orig", paragraphs, format_issues, lang_results, stats,
        )
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        assert "结构逻辑审查" not in content
