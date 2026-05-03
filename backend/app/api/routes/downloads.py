import os
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import OutputFile, ReviewTask
from app.db.session import get_db

router = APIRouter()

_MEDIA_TYPES = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".html": "text/html",
}


@router.get("/tasks/{task_id}/downloads")
def get_task_downloads(task_id: str, db: Session = Depends(get_db)):
    task = db.query(ReviewTask).filter(ReviewTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")

    output_files = (
        db.query(OutputFile)
        .filter(OutputFile.task_id == task_id)
        .all()
    )

    files = []
    for f in output_files:
        files.append({
            "type": f.file_type,
            "filename": f.filename,
            "download_url": f"/api/files/download/{f.id}",
        })

    return {"files": files}


@router.get("/files/download/{file_id}")
def download_file(file_id: str, db: Session = Depends(get_db)):
    output_file = db.query(OutputFile).filter(OutputFile.id == file_id).first()
    if not output_file:
        raise HTTPException(status_code=404, detail="File not found.")

    # --- path safety: resolve + relative_to ---
    resolved_file = Path(output_file.file_path).resolve()
    resolved_outputs_dir = Path(settings.STORAGE_OUTPUTS_DIR).resolve()
    try:
        resolved_file.relative_to(resolved_outputs_dir)
    except ValueError:
        raise HTTPException(status_code=404, detail="File not found.")

    if not resolved_file.is_file():
        raise HTTPException(status_code=404, detail="File not found.")

    ext = resolved_file.suffix.lower()
    media_type = _MEDIA_TYPES.get(ext, "application/octet-stream")

    return FileResponse(
        path=str(resolved_file),
        filename=output_file.filename,
        media_type=media_type,
    )
