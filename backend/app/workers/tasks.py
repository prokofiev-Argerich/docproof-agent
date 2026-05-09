import os
import time
from datetime import datetime
from pathlib import Path

from app.workers.celery_app import celery_app
from app.core.enums import TaskStatus
from app.core.exceptions import TaskCancelled
from app.db.models import (
    Document,
    FormatIssueRecord,
    OutputFile,
    Paragraph,
    ReviewResult,
    ReviewTask,
)
from app.db.session import SessionLocal
from app.schemas.task import ReviewConfig
from app.services.pipeline import run_review_pipeline


def _file_type_from_path(file_path: str) -> str:
    """Infer file_type string from output file extension."""
    ext = Path(file_path).suffix.lower()
    mapping = {
        ".docx": "review_docx",
        ".xlsx": "review_table",
        ".html": "report",
    }
    return mapping.get(ext, "unknown")


@celery_app.task(name="process_review_task", bind=True)
def process_review_task(self, task_id: str) -> dict:
    """Run the review pipeline for *task_id*.

    Status flow: queued -> parsing -> completed | failed.
    """
    db = SessionLocal()
    try:
        return _execute(db, task_id)
    finally:
        db.close()


def _execute(db, task_id: str) -> dict:
    # ---- load task --------------------------------------------------------
    task = db.query(ReviewTask).filter(ReviewTask.id == task_id).first()
    if not task:
        return {"status": "error", "detail": f"Task {task_id} not found"}

    def _check_control() -> None:
        db.refresh(task)
        if task.status == TaskStatus.CANCELLED.value:
            raise TaskCancelled()
        while task.status == TaskStatus.PAUSED.value:
            time.sleep(3)
            db.refresh(task)
            if task.status == TaskStatus.CANCELLED.value:
                raise TaskCancelled()

    def _control_callback() -> None:
        _check_control()

    # ---- handle pause/cancel that happened while still queued -------------
    try:
        _check_control()
    except TaskCancelled:
        task.status = TaskStatus.CANCELLED.value
        task.finished_at = datetime.utcnow()
        db.commit()
        return {"status": TaskStatus.CANCELLED.value}

    # ---- mark as parsing --------------------------------------------------
    task.status = TaskStatus.PARSING.value
    task.started_at = datetime.utcnow()
    db.commit()

    # ---- load document ----------------------------------------------------
    doc = db.query(Document).filter(Document.id == task.document_id).first()
    if not doc:
        _fail(db, task, f"Document {task.document_id} not found")
        return {"status": TaskStatus.FAILED.value}

    # ---- build config & run pipeline --------------------------------------
    def _update_progress(
        status: str,
        progress: float,
        *,
        processed_chars: int | None = None,
        total_chars: int | None = None,
        processed_paragraphs: int | None = None,
        total_paragraphs: int | None = None,
    ) -> None:
        _check_control()
        task.status = status
        task.progress = progress
        if processed_chars is not None:
            task.processed_chars = processed_chars
        if total_chars is not None:
            task.total_chars = total_chars
        if processed_paragraphs is not None:
            task.processed_paragraphs = processed_paragraphs
        if total_paragraphs is not None:
            task.total_paragraphs = total_paragraphs
        db.commit()

    try:
        config = ReviewConfig(
            review_mode=task.review_mode,
            review_strength=task.review_strength,
            split_mode=task.split_mode,
            formula_mode=task.formula_mode,
            output_mode=task.output_mode,
            style_template_id=task.style_template_id,
        )

        result = run_review_pipeline(
            task_id=task_id,
            file_path=doc.file_path,
            original_filename=doc.original_filename,
            config=config,
            progress_callback=_update_progress,
            control_callback=_control_callback,
        )
    except TaskCancelled:
        task.status = TaskStatus.CANCELLED.value
        task.finished_at = datetime.utcnow()
        db.commit()
        return {"status": TaskStatus.CANCELLED.value}
    except Exception as exc:
        _fail(db, task, str(exc))
        return {"status": TaskStatus.FAILED.value}

    # ---- persist pipeline results to DB -----------------------------------
    try:
        uid_map = _persist_paragraphs(db, task_id, result.paragraphs)
        _persist_format_issues(db, task_id, result.format_issues, uid_map)
        _persist_review_results(db, task_id, result.language_results, uid_map)
        _update_document_stats(db, task.document_id, result)

        # ---- save output_files --------------------------------------------
        output_paths = result.stats.get("output_files", [])
        for fpath in output_paths:
            record = OutputFile(
                task_id=task_id,
                file_type=_file_type_from_path(fpath),
                filename=os.path.basename(fpath),
                file_path=fpath,
            )
            db.add(record)

        # ---- update task stats & mark completed ---------------------------
        stats = result.stats
        task.total_paragraphs = stats.get("total_paragraphs", 0)
        task.processed_paragraphs = stats.get("processable_paragraphs", 0)
        task.skipped_paragraphs = stats.get("skipped_paragraphs", 0)
        task.failed_paragraphs = 0
        task.status = TaskStatus.COMPLETED.value
        task.progress = 1.0
        task.finished_at = datetime.utcnow()

        db.commit()
    except Exception as exc:
        db.rollback()
        # Re-fetch task after rollback so the failed status write is clean
        task = db.query(ReviewTask).filter(ReviewTask.id == task_id).first()
        _fail(db, task, f"Persistence error: {exc}")
        return {"status": TaskStatus.FAILED.value}

    return {"status": TaskStatus.COMPLETED.value}


# ---------------------------------------------------------------------------
# Persistence helpers
# ---------------------------------------------------------------------------

def _persist_paragraphs(db, task_id, paragraphs):
    """Write ParsedParagraph list to the paragraphs table.

    Returns a dict mapping paragraph_uid -> Paragraph.id for FK lookups.
    """
    uid_map: dict[str, str] = {}
    for p in paragraphs:
        record = Paragraph(
            task_id=task_id,
            paragraph_index=p.index,
            paragraph_uid=p.uid,
            section_title=p.section_title,
            chapter_title=p.chapter_title,
            paragraph_type=p.paragraph_type.value,
            text=p.text,
            style_name=p.style_name,
            has_formula=p.has_formula,
            has_table=p.has_table,
            has_image=p.has_image,
            should_process=p.should_process,
            skip_reason=p.skip_reason,
        )
        db.add(record)
        db.flush()  # generate record.id
        uid_map[p.uid] = record.id
    return uid_map


def _persist_format_issues(db, task_id, format_issues, uid_map):
    """Write FormatIssue list to the format_issues table.

    If a format issue's paragraph_uid is not in uid_map, paragraph_id is set
    to None (the column is nullable).
    """
    for fi in format_issues:
        paragraph_id = uid_map.get(fi.paragraph_uid) if fi.paragraph_uid else None
        record = FormatIssueRecord(
            task_id=task_id,
            paragraph_id=paragraph_id,
            issue_type=fi.issue_type,
            issue_name=fi.issue_name,
            actual_value=fi.actual_value,
            expected_value=fi.expected_value,
            severity=fi.severity.value,
            suggestion=fi.suggestion,
        )
        db.add(record)


def _persist_review_results(db, task_id, language_results, uid_map):
    """Write LanguageReviewResult list to the review_results table.

    Raises ValueError if a result's paragraph_uid is missing from uid_map,
    since that indicates pipeline data inconsistency.
    """
    for lr in language_results:
        paragraph_id = uid_map.get(lr.paragraph_uid)
        if paragraph_id is None:
            raise ValueError(
                f"LanguageReviewResult references unknown paragraph_uid "
                f"'{lr.paragraph_uid}' — pipeline data is inconsistent"
            )
        record = ReviewResult(
            task_id=task_id,
            paragraph_id=paragraph_id,
            status=lr.status,
            need_revision=lr.need_revision,
            revised_text=lr.revised_text,
            language_issues=[
                issue.model_dump() for issue in lr.language_issues
            ],
            suggestions=lr.suggestions,
            reasons=lr.reasons,
            risk_level=lr.risk_level.value,
            error_message=lr.error_message,
            prompt_tokens=lr._usage_metadata.get("prompt_tokens") if lr._usage_metadata else None,
            completion_tokens=lr._usage_metadata.get("completion_tokens") if lr._usage_metadata else None,
            llm_model=lr._usage_metadata.get("model") if lr._usage_metadata else None,
        )
        db.add(record)


def _update_document_stats(db, document_id, result):
    """Update Document aggregate fields from pipeline result."""
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        return

    paragraphs = result.paragraphs
    doc.paragraph_count = len(paragraphs)

    # Prefer stats word_count if pipeline provides it; otherwise count chars
    word_count = result.stats.get("word_count")
    if word_count is not None:
        doc.word_count = word_count
    else:
        doc.word_count = sum(len(p.text or "") for p in paragraphs)

    doc.has_formula = any(p.has_formula for p in paragraphs)
    doc.has_table = any(p.has_table for p in paragraphs)
    doc.has_image = any(p.has_image for p in paragraphs)


def _fail(db, task: ReviewTask, message: str) -> None:
    """Mark a task as failed with an error message."""
    task.status = TaskStatus.FAILED.value
    task.error_message = message
    task.finished_at = datetime.utcnow()
    db.commit()
