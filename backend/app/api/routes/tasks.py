import logging
import uuid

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
    total = task.total_paragraphs or 0
    processed = task.processed_paragraphs or 0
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
