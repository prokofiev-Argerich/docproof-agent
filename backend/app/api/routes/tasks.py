import logging
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.enums import TaskStatus
from app.db.models import Document, ReviewTask
from app.db.session import get_db
from app.schemas.task import TaskCreateRequest, TaskStatusResponse

router = APIRouter()
logger = logging.getLogger(__name__)

_MVP_SPLIT_MODE = "paragraph"
_MVP_FORMULA_MODE = "skip"
_MVP_OUTPUT_MODE = "appendix"

_TERMINAL_STATUSES = {
    TaskStatus.COMPLETED.value,
    TaskStatus.FAILED.value,
    TaskStatus.CANCELLED.value,
    TaskStatus.PARTIAL_COMPLETED.value,
}

_PAUSEABLE_STATUSES = {
    TaskStatus.QUEUED.value,
    TaskStatus.PARSING.value,
    TaskStatus.CLASSIFYING.value,
    TaskStatus.CHECKING_FORMAT.value,
    TaskStatus.REVIEWING_LANGUAGE.value,
}

_CANCELLABLE_STATUSES = {
    TaskStatus.QUEUED.value,
    TaskStatus.PARSING.value,
    TaskStatus.CLASSIFYING.value,
    TaskStatus.CHECKING_FORMAT.value,
    TaskStatus.REVIEWING_LANGUAGE.value,
    TaskStatus.GENERATING_OUTPUTS.value,
    TaskStatus.PAUSED.value,
}


def _to_response(task: ReviewTask) -> TaskStatusResponse:
    total = task.total_paragraphs or 0
    processed = task.processed_paragraphs or 0
    progress = task.progress or 0.0
    if progress == 0.0:
        progress = processed / total if total > 0 else 0.0
    return TaskStatusResponse(
        task_id=task.id,
        status=task.status,
        total_paragraphs=total,
        processed_paragraphs=processed,
        skipped_paragraphs=task.skipped_paragraphs or 0,
        failed_paragraphs=task.failed_paragraphs or 0,
        progress=round(progress, 4),
    )


@router.post("", response_model=TaskStatusResponse, status_code=201)
def create_task(req: TaskCreateRequest, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == req.document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    if req.split_mode != _MVP_SPLIT_MODE:
        raise HTTPException(status_code=501, detail=f"split_mode={req.split_mode!r} not implemented.")
    if req.formula_mode.value != _MVP_FORMULA_MODE:
        raise HTTPException(status_code=501, detail=f"formula_mode={req.formula_mode.value!r} not implemented.")
    if req.output_mode != _MVP_OUTPUT_MODE:
        raise HTTPException(status_code=501, detail=f"output_mode={req.output_mode!r} not implemented.")

    task_id = str(uuid.uuid4())
    task = ReviewTask(
        id=task_id, document_id=req.document_id, status=TaskStatus.QUEUED.value,
        review_mode=req.review_mode.value, review_strength=req.review_strength.value,
        split_mode=req.split_mode, formula_mode=req.formula_mode.value,
        output_mode=req.output_mode, style_template_id=req.style_template_id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    try:
        from app.workers.tasks import process_review_task
        process_review_task.delay(task_id)
    except Exception as exc:
        logger.error("Failed to enqueue task %s: %s", task_id, exc)
        task.status = TaskStatus.FAILED.value
        task.error_message = f"Failed to enqueue: {exc}"
        db.commit()
        db.refresh(task)
    return TaskStatusResponse(task_id=task.id, status=task.status)


@router.get("/{task_id}", response_model=TaskStatusResponse)
def get_task_status(task_id: str, db: Session = Depends(get_db)):
    task = db.query(ReviewTask).filter(ReviewTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    return _to_response(task)


@router.post("/{task_id}/cancel", response_model=TaskStatusResponse)
def cancel_task(task_id: str, db: Session = Depends(get_db)):
    task = db.query(ReviewTask).filter(ReviewTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    if task.status not in _CANCELLABLE_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel task in status {task.status!r}.",
        )
    task.status = TaskStatus.CANCELLED.value
    task.previous_status = None
    task.finished_at = datetime.utcnow()
    db.commit()
    db.refresh(task)
    return _to_response(task)


@router.post("/{task_id}/pause", response_model=TaskStatusResponse)
def pause_task(task_id: str, db: Session = Depends(get_db)):
    task = db.query(ReviewTask).filter(ReviewTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    if task.status == TaskStatus.PAUSED.value:
        raise HTTPException(status_code=400, detail="Task is already paused.")
    if task.status not in _PAUSEABLE_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot pause task in status {task.status!r}.",
        )
    task.previous_status = task.status
    task.status = TaskStatus.PAUSED.value
    db.commit()
    db.refresh(task)
    return _to_response(task)


@router.post("/{task_id}/resume", response_model=TaskStatusResponse)
def resume_task(task_id: str, db: Session = Depends(get_db)):
    task = db.query(ReviewTask).filter(ReviewTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    if task.status != TaskStatus.PAUSED.value:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot resume task in status {task.status!r}.",
        )
    task.status = task.previous_status or TaskStatus.REVIEWING_LANGUAGE.value
    task.previous_status = None
    db.commit()
    db.refresh(task)
    return _to_response(task)
