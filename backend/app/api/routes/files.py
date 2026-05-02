import os
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Document
from app.db.session import get_db
from app.schemas.task import UploadResponse

router = APIRouter()

_SAFE_FILENAME_RE = re.compile(r'[^\w一-鿿\-. ]', re.UNICODE)


def _safe_filename(name: str) -> str:
    return _SAFE_FILENAME_RE.sub("_", name)


@router.post("/upload", response_model=UploadResponse)
async def upload_file(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".docx"):
        raise HTTPException(status_code=400, detail="Only .docx files are accepted.")

    safe_name = _safe_filename(file.filename)
    doc_id = str(uuid.uuid4())
    save_dir = os.path.join(settings.STORAGE_UPLOADS_DIR, doc_id)
    os.makedirs(save_dir, exist_ok=True)
    save_path = os.path.join(save_dir, safe_name)

    content = await file.read()
    file_size = len(content)
    with open(save_path, "wb") as f:
        f.write(content)

    doc = Document(
        id=doc_id,
        original_filename=file.filename,
        file_path=save_path,
        file_size=file_size,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    return UploadResponse(
        document_id=doc.id,
        filename=doc.original_filename,
        file_size=doc.file_size,
    )
