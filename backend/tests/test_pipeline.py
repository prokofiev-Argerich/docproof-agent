import os
import shutil
import uuid
from pathlib import Path

import pytest
from docx import Document

from app.core.config import settings
from app.core.enums import ParagraphType, ReviewMode, RiskLevel
from app.schemas.output import ReviewPipelineResult
from app.schemas.task import ReviewConfig
from app.services.pipeline import run_review_pipeline, _make_safe_name


@pytest.fixture
def sample_docx(tmp_path):
    doc = Document()
    doc.add_heading("测试论文标题", level=1)
    doc.add_paragraph("这个东西能够完全解决该问题，显著提升了系统性能。")
    doc.add_paragraph("本文提出了一种基于深度学习的方法来处理自然语言。")
    doc.add_paragraph("")
    doc.add_heading("参考文献", level=1)
    doc.add_paragraph("[1] 张三. 测试文献. 2024.")
    path = str(tmp_path / "test_paper.docx")
    doc.save(path)
    return path


@pytest.fixture
def task_id():
    return str(uuid.uuid4())


@pytest.fixture(autouse=True)
def cleanup_outputs():
    yield
    out_dir = settings.STORAGE_OUTPUTS_DIR
    if os.path.exists(out_dir):
        for name in os.listdir(out_dir):
            full = os.path.join(out_dir, name)
            if os.path.isdir(full):
                shutil.rmtree(full, ignore_errors=True)


class TestMakeSafeName:
    def test_removes_extension(self):
        assert _make_safe_name("paper.docx") == "paper"

    def test_replaces_illegal_chars(self):
        result = _make_safe_name('my<file>:name|"test?.docx')
        assert "<" not in result
        assert ">" not in result
        assert ":" not in result
        assert "|" not in result
        assert '"' not in result
        assert "?" not in result
        assert "*" not in result

    def test_chinese_filename(self):
        result = _make_safe_name("毕业论文终稿.docx")
        assert result == "毕业论文终稿"

    def test_spaces_preserved(self):
        result = _make_safe_name("my paper.docx")
        assert result == "my paper"


class TestRunReviewPipelineCombined:
    def test_returns_pipeline_result(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.COMBINED)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        assert isinstance(result, ReviewPipelineResult)
        assert result.task_id == task_id
        assert result.original_filename == "test_paper.docx"
        assert result.original_file_path == sample_docx

    def test_combined_has_format_and_language(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.COMBINED)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        assert isinstance(result.format_issues, list)
        assert isinstance(result.language_results, list)

    def test_paragraphs_classified(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.COMBINED)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        types = {p.paragraph_type for p in result.paragraphs}
        assert ParagraphType.HEADING in types
        assert ParagraphType.BODY in types

    def test_output_dir_created(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.COMBINED)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        assert os.path.isdir(result.output_dir)
        assert task_id in result.output_dir

    def test_output_files_generated(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.COMBINED)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        files = result.stats["output_files"]
        assert len(files) == 3
        for f in files:
            assert os.path.isfile(f)

    def test_stats_keys(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.COMBINED)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        for key in (
            "total_paragraphs",
            "processable_paragraphs",
            "skipped_paragraphs",
            "format_issue_count",
            "language_result_count",
            "need_revision_count",
            "output_files",
        ):
            assert key in result.stats

    def test_original_docx_not_modified(self, sample_docx, task_id, tmp_path):
        import hashlib

        with open(sample_docx, "rb") as f:
            hash_before = hashlib.md5(f.read()).hexdigest()

        config = ReviewConfig(review_mode=ReviewMode.COMBINED)
        run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)

        with open(sample_docx, "rb") as f:
            hash_after = hashlib.md5(f.read()).hexdigest()

        assert hash_before == hash_after


class TestRunReviewPipelineFormatOnly:
    def test_format_only_no_language(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.FORMAT_ONLY)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        assert isinstance(result.format_issues, list)
        assert result.language_results == []
        assert result.stats["language_result_count"] == 0


class TestRunReviewPipelineLanguageOnly:
    def test_language_only_no_format(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.LANGUAGE_ONLY)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        assert result.format_issues == []
        assert isinstance(result.language_results, list)
        assert result.stats["format_issue_count"] == 0


class TestRunReviewPipelineStrictReviewer:
    def test_strict_reviewer_not_implemented(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.STRICT_REVIEWER)
        with pytest.raises(NotImplementedError):
            run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)


class TestPipelinePhase8:
    def test_combined_has_logic_context(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.COMBINED)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        assert result.logic_context is not None

    def test_combined_has_global_logic_result(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.COMBINED)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        assert result.global_logic_result is not None
        assert hasattr(result.global_logic_result, "issues")
        assert hasattr(result.global_logic_result, "summary")

    def test_combined_has_strict_critic_result(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.COMBINED)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        assert result.strict_critic_result is not None
        assert hasattr(result.strict_critic_result, "findings")
        assert hasattr(result.strict_critic_result, "summary")

    def test_combined_has_risk_calibration_result(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.COMBINED)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        assert result.risk_calibration_result is not None
        assert hasattr(result.risk_calibration_result, "calibrated_issues")
        assert hasattr(result.risk_calibration_result, "calibrated_findings")
        assert hasattr(result.risk_calibration_result, "high_risk_count")
        assert hasattr(result.risk_calibration_result, "critical_risk_count")

    def test_combined_stats_include_phase8_keys(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.COMBINED)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        for key in (
            "logic_issue_count",
            "strict_finding_count",
            "high_risk_count",
            "critical_risk_count",
        ):
            assert key in result.stats

    def test_format_only_no_phase8(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.FORMAT_ONLY)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        assert result.logic_context is None
        assert result.global_logic_result is None
        assert result.strict_critic_result is None
        assert result.risk_calibration_result is None

    def test_language_only_no_phase8(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.LANGUAGE_ONLY)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        assert result.logic_context is None
        assert result.global_logic_result is None
        assert result.strict_critic_result is None
        assert result.risk_calibration_result is None


class TestPipelineOutputPaths:
    def test_output_in_storage_outputs(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.COMBINED)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        expected_prefix = str(Path(settings.STORAGE_OUTPUTS_DIR) / task_id)
        assert result.output_dir == expected_prefix
        for f in result.stats["output_files"]:
            assert f.startswith(expected_prefix)

    def test_output_files_under_configured_dir(self, sample_docx, task_id):
        """output_files paths must resolve inside STORAGE_OUTPUTS_DIR (download safety)."""
        config = ReviewConfig(review_mode=ReviewMode.COMBINED)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        resolved_base = Path(settings.STORAGE_OUTPUTS_DIR).resolve()
        for f in result.stats["output_files"]:
            resolved_f = Path(f).resolve()
            resolved_f.relative_to(resolved_base)  # raises ValueError if outside

    def test_output_filenames(self, sample_docx, task_id):
        config = ReviewConfig(review_mode=ReviewMode.COMBINED)
        result = run_review_pipeline(task_id, sample_docx, "test_paper.docx", config)
        files = result.stats["output_files"]
        basenames = [os.path.basename(f) for f in files]
        assert "test_paper_AI_review.docx" in basenames
        assert "test_paper_AI_review_table.xlsx" in basenames
        assert "test_paper_AI_report.html" in basenames


class TestPipelineControlCallback:
    def test_no_control_callback_works_unchanged(self, sample_docx, task_id):
        """Calling pipeline without control_callback behaves identically to before."""
        config = ReviewConfig(review_mode=ReviewMode.LANGUAGE_ONLY)
        result = run_review_pipeline(
            task_id,
            sample_docx,
            "test_paper.docx",
            config,
        )
        assert isinstance(result, ReviewPipelineResult)
        assert len(result.stats["output_files"]) == 3

    def test_control_callback_called_at_stage_boundaries(self, sample_docx, task_id):
        """control_callback should fire at multiple stage boundaries."""
        from unittest.mock import MagicMock

        cb = MagicMock()
        config = ReviewConfig(review_mode=ReviewMode.LANGUAGE_ONLY)
        run_review_pipeline(
            task_id,
            sample_docx,
            "test_paper.docx",
            config,
            control_callback=cb,
        )
        # At least: after parse/classify, after format check, before output gen
        assert cb.call_count >= 3

    def test_control_callback_can_cancel_pipeline(self, sample_docx, task_id):
        """If control_callback raises TaskCancelled, the pipeline aborts."""
        from app.core.exceptions import TaskCancelled

        call_count = {"n": 0}

        def cb():
            call_count["n"] += 1
            if call_count["n"] >= 1:
                raise TaskCancelled()

        config = ReviewConfig(review_mode=ReviewMode.LANGUAGE_ONLY)
        with pytest.raises(TaskCancelled):
            run_review_pipeline(
                task_id,
                sample_docx,
                "test_paper.docx",
                config,
                control_callback=cb,
            )
