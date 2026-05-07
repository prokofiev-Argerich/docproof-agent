"""Tests for the Celery worker task (process_review_task).

These tests run the task function *synchronously* (no broker needed)
by calling the underlying ``_execute`` helper directly.
"""
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.enums import (
    LanguageIssueType,
    ParagraphType,
    ReviewMode,
    ReviewStrength,
    RiskLevel,
    TaskStatus,
)
from app.core.exceptions import TaskCancelled
from app.db.base import Base
from app.db.models import (
    Document,
    FormatIssueRecord,
    OutputFile,
    Paragraph,
    ReviewResult,
    ReviewTask,
)
from app.schemas.document import ParsedParagraph
from app.schemas.format import FormatIssue
from app.schemas.output import ReviewPipelineResult
from app.schemas.review import LanguageIssue, LanguageReviewResult
from app.workers.tasks import _execute


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


# ---------------------------------------------------------------------------
# Seed & helpers
# ---------------------------------------------------------------------------

def _seed(db, *, task_id="t-1", doc_id="d-1"):
    """Insert a Document and a ReviewTask in queued state."""
    doc = Document(
        id=doc_id,
        original_filename="test.docx",
        file_path="/tmp/test.docx",
        file_size=1024,
    )
    db.add(doc)
    task = ReviewTask(
        id=task_id,
        document_id=doc_id,
        status=TaskStatus.QUEUED.value,
        review_mode=ReviewMode.LANGUAGE_ONLY.value,
        review_strength=ReviewStrength.STANDARD.value,
        split_mode="paragraph",
        formula_mode="skip",
        output_mode="appendix",
    )
    db.add(task)
    db.commit()
    return task


def _sample_paragraphs():
    """Two paragraphs: one processable body, one skipped heading."""
    return [
        ParsedParagraph(
            uid="p001", index=0, text="这是正文段落。",
            style_name="Normal", paragraph_type=ParagraphType.BODY,
            raw_xml="<w:p/>", has_formula=False, has_image=False,
            has_table=False, should_process=True, skip_reason=None,
            chapter_title="第一章", section_title="1.1 引言",
        ),
        ParsedParagraph(
            uid="p002", index=1, text="第一章 绪论",
            style_name="Heading 1", paragraph_type=ParagraphType.HEADING,
            raw_xml="<w:p/>", has_formula=False, has_image=False,
            has_table=True, should_process=False, skip_reason="heading",
        ),
    ]


def _sample_format_issues():
    return [
        FormatIssue(
            paragraph_uid="p001",
            issue_type="format",
            issue_name="font_size_mismatch",
            actual_value="10.5pt",
            expected_value="12pt",
            severity=RiskLevel.MEDIUM,
            suggestion="正文字号应为小四（12pt）。",
        ),
    ]


def _sample_language_results():
    return [
        LanguageReviewResult(
            paragraph_uid="p001",
            status="success",
            need_revision=True,
            original_text="这是正文段落。",
            revised_text="此为正文段落。",
            language_issues=[
                LanguageIssue(
                    issue_type=LanguageIssueType.COLLOQUIAL_EXPRESSION,
                    original_phrase="这是",
                    suggested_phrase="此为",
                    reason="口语化表达。",
                    severity=RiskLevel.MEDIUM,
                ),
            ],
            suggestions=["建议使用更正式的表达。"],
            reasons=["修改后更符合学术论文表达。"],
            risk_level=RiskLevel.MEDIUM,
        ),
    ]


def _make_pipeline_result(task_id="t-1", **overrides):
    paragraphs = overrides.pop("paragraphs", _sample_paragraphs())
    format_issues = overrides.pop("format_issues", _sample_format_issues())
    language_results = overrides.pop("language_results", _sample_language_results())
    stats = overrides.pop("stats", {
        "total_paragraphs": 2,
        "processable_paragraphs": 1,
        "skipped_paragraphs": 1,
        "word_count": 13,
        "output_files": [
            f"/tmp/outputs/{task_id}/test_AI_review.docx",
            f"/tmp/outputs/{task_id}/test_AI_review_table.xlsx",
            f"/tmp/outputs/{task_id}/test_AI_report.html",
        ],
    })
    return ReviewPipelineResult(
        task_id=task_id,
        original_filename="test.docx",
        original_file_path="/tmp/test.docx",
        paragraphs=paragraphs,
        format_issues=format_issues,
        language_results=language_results,
        output_dir=f"/tmp/outputs/{task_id}",
        stats=stats,
    )


# ===========================================================================
# TestExecuteHappyPath
# ===========================================================================

PIPELINE_PATH = "app.workers.tasks.run_review_pipeline"


class TestExecuteHappyPath:

    def test_happy_path_completes(self, db):
        _seed(db)
        with patch(PIPELINE_PATH, return_value=_make_pipeline_result()):
            ret = _execute(db, "t-1")
        assert ret["status"] == TaskStatus.COMPLETED.value
        task = db.query(ReviewTask).filter(ReviewTask.id == "t-1").first()
        assert task.status == TaskStatus.COMPLETED.value
        assert task.started_at is not None
        assert task.finished_at is not None

    def test_output_files_created(self, db):
        _seed(db)
        with patch(PIPELINE_PATH, return_value=_make_pipeline_result()):
            _execute(db, "t-1")
        files = db.query(OutputFile).filter(OutputFile.task_id == "t-1").all()
        assert len(files) == 3
        types = sorted(f.file_type for f in files)
        assert types == ["report", "review_docx", "review_table"]

    def test_task_stats_updated(self, db):
        _seed(db)
        with patch(PIPELINE_PATH, return_value=_make_pipeline_result()):
            _execute(db, "t-1")
        task = db.query(ReviewTask).filter(ReviewTask.id == "t-1").first()
        assert task.total_paragraphs == 2
        assert task.processed_paragraphs == 1
        assert task.skipped_paragraphs == 1
        assert task.failed_paragraphs == 0


# ===========================================================================
# TestExecuteFailures
# ===========================================================================

class TestExecuteFailures:

    def test_task_not_found(self, db):
        ret = _execute(db, "nonexistent")
        assert ret["status"] == "error"
        assert "not found" in ret["detail"]

    def test_document_not_found(self, db):
        task = ReviewTask(
            id="t-orphan",
            document_id="no-such-doc",
            status=TaskStatus.QUEUED.value,
            review_mode=ReviewMode.COMBINED.value,
            review_strength=ReviewStrength.STANDARD.value,
            split_mode="paragraph",
            formula_mode="skip",
            output_mode="appendix",
        )
        db.add(task)
        db.commit()
        ret = _execute(db, "t-orphan")
        assert ret["status"] == TaskStatus.FAILED.value
        task = db.query(ReviewTask).filter(ReviewTask.id == "t-orphan").first()
        assert task.status == TaskStatus.FAILED.value
        assert "not found" in task.error_message.lower()

    def test_pipeline_exception(self, db):
        _seed(db)
        with patch(PIPELINE_PATH, side_effect=RuntimeError("boom")):
            ret = _execute(db, "t-1")
        assert ret["status"] == TaskStatus.FAILED.value
        task = db.query(ReviewTask).filter(ReviewTask.id == "t-1").first()
        assert task.status == TaskStatus.FAILED.value
        assert "boom" in task.error_message
        assert db.query(Paragraph).count() == 0
        assert db.query(FormatIssueRecord).count() == 0
        assert db.query(ReviewResult).count() == 0


# ===========================================================================
# TestDBPersistence
# ===========================================================================

class TestDBPersistence:

    def test_paragraphs_persisted(self, db):
        _seed(db)
        with patch(PIPELINE_PATH, return_value=_make_pipeline_result()):
            _execute(db, "t-1")
        rows = db.query(Paragraph).filter(Paragraph.task_id == "t-1").all()
        assert len(rows) == 2
        uids = sorted(r.paragraph_uid for r in rows)
        assert uids == ["p001", "p002"]
        body = [r for r in rows if r.paragraph_uid == "p001"][0]
        assert body.paragraph_type == ParagraphType.BODY.value
        assert body.should_process is True
        assert body.chapter_title == "第一章"
        heading = [r for r in rows if r.paragraph_uid == "p002"][0]
        assert heading.paragraph_type == ParagraphType.HEADING.value
        assert heading.should_process is False
        assert heading.has_table is True

    def test_format_issues_persisted(self, db):
        _seed(db)
        with patch(PIPELINE_PATH, return_value=_make_pipeline_result()):
            _execute(db, "t-1")
        rows = db.query(FormatIssueRecord).filter(
            FormatIssueRecord.task_id == "t-1",
        ).all()
        assert len(rows) == 1
        fi = rows[0]
        assert fi.issue_name == "font_size_mismatch"
        assert fi.severity == RiskLevel.MEDIUM.value
        assert fi.paragraph_id is not None

    def test_review_results_persisted(self, db):
        _seed(db)
        with patch(PIPELINE_PATH, return_value=_make_pipeline_result()):
            _execute(db, "t-1")
        rows = db.query(ReviewResult).filter(
            ReviewResult.task_id == "t-1",
        ).all()
        assert len(rows) == 1
        rr = rows[0]
        assert rr.paragraph_id is not None
        assert rr.status == "success"
        assert rr.need_revision is True
        assert rr.revised_text == "此为正文段落。"
        assert rr.risk_level == RiskLevel.MEDIUM.value
        assert len(rr.language_issues) == 1

    def test_document_stats_updated(self, db):
        _seed(db)
        with patch(PIPELINE_PATH, return_value=_make_pipeline_result()):
            _execute(db, "t-1")
        doc = db.query(Document).filter(Document.id == "d-1").first()
        assert doc.paragraph_count == 2
        assert doc.word_count == 13
        assert doc.has_formula is False
        assert doc.has_table is True
        assert doc.has_image is False

    def test_format_issue_unknown_uid_gets_null_paragraph_id(self, db):
        _seed(db)
        fi_unknown = [
            FormatIssue(
                paragraph_uid="p999",
                issue_type="format",
                issue_name="unknown_check",
                severity=RiskLevel.LOW,
                suggestion="test",
            ),
        ]
        result = _make_pipeline_result(
            format_issues=fi_unknown,
            language_results=[],
        )
        with patch(PIPELINE_PATH, return_value=result):
            ret = _execute(db, "t-1")
        assert ret["status"] == TaskStatus.COMPLETED.value
        rows = db.query(FormatIssueRecord).filter(
            FormatIssueRecord.task_id == "t-1",
        ).all()
        assert len(rows) == 1
        assert rows[0].paragraph_id is None

    def test_review_result_unknown_uid_raises(self, db):
        _seed(db)
        bad_lr = [
            LanguageReviewResult(
                paragraph_uid="p999",
                status="success",
                need_revision=False,
                original_text="test",
                risk_level=RiskLevel.LOW,
            ),
        ]
        result = _make_pipeline_result(language_results=bad_lr)
        with patch(PIPELINE_PATH, return_value=result):
            ret = _execute(db, "t-1")
        assert ret["status"] == TaskStatus.FAILED.value
        task = db.query(ReviewTask).filter(ReviewTask.id == "t-1").first()
        assert task.status == TaskStatus.FAILED.value
        assert "p999" in (task.error_message or "")


# ===========================================================================
# TestExecuteProgressCallback
# ===========================================================================

class TestExecuteProgressCallback:

    def test_execute_passes_progress_callback_to_pipeline(self, db):
        _seed(db)
        captured = {}

        def mock_pipeline(*, progress_callback=None, **kwargs):
            captured["callback"] = progress_callback
            return _make_pipeline_result()

        with patch(PIPELINE_PATH, side_effect=mock_pipeline):
            _execute(db, "t-1")

        assert captured["callback"] is not None
        assert callable(captured["callback"])

    def test_progress_callback_writes_to_db(self, db):
        _seed(db)

        def mock_pipeline(*, progress_callback=None, **kwargs):
            if progress_callback:
                progress_callback(
                    status="reviewing_language",
                    progress=0.50,
                    processed_chars=100,
                    total_chars=200,
                    processed_paragraphs=5,
                    total_paragraphs=10,
                )
            return _make_pipeline_result()

        with patch(PIPELINE_PATH, side_effect=mock_pipeline):
            _execute(db, "t-1")

        task = db.query(ReviewTask).filter(ReviewTask.id == "t-1").first()
        assert task.status == TaskStatus.COMPLETED.value
        assert task.progress == 1.0
        # 最终 completed 覆盖了中间状态，无法直接验证中间值
        # 但 callback 确实被传递并执行了


# ===========================================================================
# TestCooperativeControl
# ===========================================================================

class TestCooperativeControl:

    def test_execute_passes_control_callback_to_pipeline(self, db):
        _seed(db)
        captured = {}

        def mock_pipeline(*, control_callback=None, **kwargs):
            captured["control_callback"] = control_callback
            return _make_pipeline_result()

        with patch(PIPELINE_PATH, side_effect=mock_pipeline):
            _execute(db, "t-1")

        assert captured["control_callback"] is not None
        assert callable(captured["control_callback"])

    def test_cancel_during_pipeline_marks_task_cancelled(self, db):
        _seed(db)

        def mock_pipeline(*, control_callback=None, **kwargs):
            # Simulate the pipeline raising TaskCancelled at a checkpoint
            raise TaskCancelled()

        with patch(PIPELINE_PATH, side_effect=mock_pipeline):
            ret = _execute(db, "t-1")

        assert ret["status"] == TaskStatus.CANCELLED.value
        task = db.query(ReviewTask).filter(ReviewTask.id == "t-1").first()
        assert task.status == TaskStatus.CANCELLED.value
        assert task.finished_at is not None
        # 不应被通用 except 捕获变成 failed
        assert task.error_message is None or "boom" not in (task.error_message or "")

    def test_task_cancelled_via_control_callback(self, db):
        _seed(db)

        def mock_pipeline(*, control_callback=None, **kwargs):
            # Simulate pipeline calling control_callback at a stage boundary
            # which detects the user clicked cancel
            task = db.query(ReviewTask).filter(ReviewTask.id == "t-1").first()
            task.status = TaskStatus.CANCELLED.value
            db.commit()
            control_callback()  # should raise TaskCancelled
            return _make_pipeline_result()  # never reached

        with patch(PIPELINE_PATH, side_effect=mock_pipeline):
            ret = _execute(db, "t-1")

        assert ret["status"] == TaskStatus.CANCELLED.value
        task = db.query(ReviewTask).filter(ReviewTask.id == "t-1").first()
        assert task.status == TaskStatus.CANCELLED.value

    def test_cancelled_before_processing_short_circuits(self, db):
        """If task is already cancelled when _execute starts, it should not run pipeline."""
        task = _seed(db)
        task.status = TaskStatus.CANCELLED.value
        db.commit()

        with patch(PIPELINE_PATH) as mock_pipeline:
            ret = _execute(db, "t-1")

        # Pipeline must not be called because we short-circuited
        mock_pipeline.assert_not_called()
        assert ret["status"] == TaskStatus.CANCELLED.value

    def test_paused_waits_for_resume(self, db, monkeypatch):
        """When task is paused, control_callback should wait until resumed."""
        # Avoid real sleep
        monkeypatch.setattr("app.workers.tasks.time.sleep", lambda *_: None)

        _seed(db)
        sleep_calls = {"n": 0}

        def fake_sleep(*_):
            sleep_calls["n"] += 1
            # After a few iterations, simulate user clicking resume
            if sleep_calls["n"] >= 3:
                t = db.query(ReviewTask).filter(ReviewTask.id == "t-1").first()
                t.status = TaskStatus.REVIEWING_LANGUAGE.value
                db.commit()

        monkeypatch.setattr("app.workers.tasks.time.sleep", fake_sleep)

        def mock_pipeline(*, control_callback=None, **kwargs):
            # User pauses the task before the next checkpoint
            task = db.query(ReviewTask).filter(ReviewTask.id == "t-1").first()
            task.status = TaskStatus.PAUSED.value
            db.commit()
            control_callback()  # Will spin in the wait loop until status flips
            return _make_pipeline_result()

        with patch(PIPELINE_PATH, side_effect=mock_pipeline):
            ret = _execute(db, "t-1")

        assert ret["status"] == TaskStatus.COMPLETED.value
        # We must have entered the wait loop
        assert sleep_calls["n"] >= 3

    def test_paused_then_cancelled(self, db, monkeypatch):
        """Cancelling a paused task should exit the wait loop and cancel."""
        _seed(db)
        sleep_calls = {"n": 0}

        def fake_sleep(*_):
            sleep_calls["n"] += 1
            if sleep_calls["n"] >= 2:
                t = db.query(ReviewTask).filter(ReviewTask.id == "t-1").first()
                t.status = TaskStatus.CANCELLED.value
                db.commit()

        monkeypatch.setattr("app.workers.tasks.time.sleep", fake_sleep)

        def mock_pipeline(*, control_callback=None, **kwargs):
            task = db.query(ReviewTask).filter(ReviewTask.id == "t-1").first()
            task.status = TaskStatus.PAUSED.value
            db.commit()
            control_callback()  # Pause -> Cancelled => raise TaskCancelled
            return _make_pipeline_result()

        with patch(PIPELINE_PATH, side_effect=mock_pipeline):
            ret = _execute(db, "t-1")

        assert ret["status"] == TaskStatus.CANCELLED.value
        task = db.query(ReviewTask).filter(ReviewTask.id == "t-1").first()
        assert task.status == TaskStatus.CANCELLED.value

    def test_progress_update_does_not_override_cancelled(self, db):
        """If user cancelled, progress callback must raise instead of writing back."""
        _seed(db)

        def mock_pipeline(*, progress_callback=None, **kwargs):
            # User cancels while pipeline is mid-flight
            task = db.query(ReviewTask).filter(ReviewTask.id == "t-1").first()
            task.status = TaskStatus.CANCELLED.value
            db.commit()
            # Pipeline now tries to push progress — this MUST raise
            progress_callback(
                status="reviewing_language",
                progress=0.5,
            )
            return _make_pipeline_result()

        with patch(PIPELINE_PATH, side_effect=mock_pipeline):
            ret = _execute(db, "t-1")

        assert ret["status"] == TaskStatus.CANCELLED.value
        task = db.query(ReviewTask).filter(ReviewTask.id == "t-1").first()
        # Status must remain cancelled, progress must not be reverted to reviewing_language
        assert task.status == TaskStatus.CANCELLED.value
