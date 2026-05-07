import io
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.main import app


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr("app.core.config.settings.STORAGE_UPLOADS_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr("app.core.config.settings.STORAGE_OUTPUTS_DIR", str(tmp_path / "outputs"))
    os.makedirs(str(tmp_path / "uploads"), exist_ok=True)
    os.makedirs(str(tmp_path / "outputs"), exist_ok=True)

    # Mock Celery task so tests don't need a running broker
    monkeypatch.setattr(
        "app.workers.tasks.process_review_task.delay",
        lambda task_id: None,
    )

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def _make_docx_bytes() -> bytes:
    from docx import Document as DocxDocument
    doc = DocxDocument()
    doc.add_paragraph("Test paragraph.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ---- Health ----

def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


# ---- File Upload ----

def test_upload_non_docx_rejected(client):
    resp = client.post(
        "/api/files/upload",
        files={"file": ("test.txt", b"hello", "text/plain")},
    )
    assert resp.status_code == 400
    assert "docx" in resp.json()["detail"].lower()


def test_upload_docx_success(client):
    data = _make_docx_bytes()
    resp = client.post(
        "/api/files/upload",
        files={"file": ("paper.docx", data, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "document_id" in body
    assert body["filename"] == "paper.docx"
    assert body["file_size"] > 0


def test_upload_docx_creates_db_record(client, db_session):
    from app.db.models import Document
    data = _make_docx_bytes()
    resp = client.post(
        "/api/files/upload",
        files={"file": ("my_paper.docx", data, "application/octet-stream")},
    )
    doc_id = resp.json()["document_id"]
    doc = db_session.query(Document).filter(Document.id == doc_id).first()
    assert doc is not None
    assert doc.original_filename == "my_paper.docx"


# ---- Helper ----

def _upload_doc(client) -> str:
    data = _make_docx_bytes()
    resp = client.post(
        "/api/files/upload",
        files={"file": ("paper.docx", data, "application/octet-stream")},
    )
    return resp.json()["document_id"]


# ---- Create Task ----

def test_create_task_document_not_found(client):
    resp = client.post("/api/tasks", json={
        "document_id": "nonexistent-id",
    })
    assert resp.status_code == 404


def test_create_task_success(client):
    doc_id = _upload_doc(client)
    resp = client.post("/api/tasks", json={
        "document_id": doc_id,
    })
    assert resp.status_code == 201
    body = resp.json()
    assert "task_id" in body
    assert body["status"] == "queued"


def test_create_task_unsupported_split_mode(client):
    doc_id = _upload_doc(client)
    resp = client.post("/api/tasks", json={
        "document_id": doc_id,
        "split_mode": "sentence",
    })
    assert resp.status_code == 501


def test_create_task_unsupported_formula_mode(client):
    doc_id = _upload_doc(client)
    resp = client.post("/api/tasks", json={
        "document_id": doc_id,
        "formula_mode": "text_only",
    })
    assert resp.status_code == 501


def test_create_task_unsupported_output_mode(client):
    doc_id = _upload_doc(client)
    resp = client.post("/api/tasks", json={
        "document_id": doc_id,
        "output_mode": "inline",
    })
    assert resp.status_code == 501


# ---- Task Status ----

def test_get_task_status_not_found(client):
    resp = client.get("/api/tasks/nonexistent-id")
    assert resp.status_code == 404


def test_get_task_status_success(client):
    doc_id = _upload_doc(client)
    create_resp = client.post("/api/tasks", json={
        "document_id": doc_id,
    })
    task_id = create_resp.json()["task_id"]

    resp = client.get(f"/api/tasks/{task_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["task_id"] == task_id
    assert body["status"] == "queued"
    assert body["total_paragraphs"] == 0
    assert body["processed_paragraphs"] == 0
    assert body["skipped_paragraphs"] == 0
    assert body["failed_paragraphs"] == 0
    assert body["progress"] == 0.0


def test_get_task_status_uses_task_progress(client, db_session):
    from app.db.models import ReviewTask
    from app.core.enums import TaskStatus

    doc_id = _upload_doc(client)
    create_resp = client.post("/api/tasks", json={"document_id": doc_id})
    task_id = create_resp.json()["task_id"]

    task = db_session.query(ReviewTask).filter(ReviewTask.id == task_id).first()
    task.progress = 0.75
    task.status = TaskStatus.REVIEWING_LANGUAGE.value
    db_session.commit()

    resp = client.get(f"/api/tasks/{task_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["progress"] == 0.75
    assert body["status"] == "reviewing_language"


def test_get_task_status_fallback_to_paragraph_ratio(client, db_session):
    from app.db.models import ReviewTask
    from app.core.enums import TaskStatus

    doc_id = _upload_doc(client)
    create_resp = client.post("/api/tasks", json={"document_id": doc_id})
    task_id = create_resp.json()["task_id"]

    task = db_session.query(ReviewTask).filter(ReviewTask.id == task_id).first()
    task.progress = 0.0
    task.status = TaskStatus.REVIEWING_LANGUAGE.value
    task.total_paragraphs = 10
    task.processed_paragraphs = 5
    db_session.commit()

    resp = client.get(f"/api/tasks/{task_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["progress"] == 0.5


# ---- Task Downloads ----

def _create_task(client) -> str:
    doc_id = _upload_doc(client)
    resp = client.post("/api/tasks", json={"document_id": doc_id})
    return resp.json()["task_id"]


def test_task_downloads_not_found(client):
    resp = client.get("/api/tasks/nonexistent-id/downloads")
    assert resp.status_code == 404


def test_task_downloads_empty(client):
    task_id = _create_task(client)
    resp = client.get(f"/api/tasks/{task_id}/downloads")
    assert resp.status_code == 200
    assert resp.json() == {"files": []}


def test_task_downloads_success(client, db_session, tmp_path):
    from app.db.models import OutputFile
    task_id = _create_task(client)

    # Create a real file inside the outputs dir
    task_dir = tmp_path / "outputs" / task_id
    task_dir.mkdir(parents=True, exist_ok=True)
    docx_path = task_dir / "paper_AI_review.docx"
    docx_path.write_bytes(b"fake-docx-content")

    of = OutputFile(
        id="file-001",
        task_id=task_id,
        file_type="review_docx",
        filename="paper_AI_review.docx",
        file_path=str(docx_path),
    )
    db_session.add(of)
    db_session.commit()

    resp = client.get(f"/api/tasks/{task_id}/downloads")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["files"]) == 1
    assert body["files"][0]["type"] == "review_docx"
    assert body["files"][0]["filename"] == "paper_AI_review.docx"
    assert body["files"][0]["download_url"] == "/api/files/download/file-001"


# ---- File Download ----

def test_download_file_not_found(client):
    resp = client.get("/api/files/download/nonexistent-id")
    assert resp.status_code == 404


def test_download_file_disk_missing(client, db_session, tmp_path):
    from app.db.models import OutputFile
    task_id = _create_task(client)

    # DB record exists but file does not exist on disk
    missing_path = tmp_path / "outputs" / task_id / "missing.docx"
    of = OutputFile(
        id="file-missing",
        task_id=task_id,
        file_type="review_docx",
        filename="missing.docx",
        file_path=str(missing_path),
    )
    db_session.add(of)
    db_session.commit()

    resp = client.get("/api/files/download/file-missing")
    assert resp.status_code == 404


def test_download_file_success(client, db_session, tmp_path):
    from app.db.models import OutputFile
    task_id = _create_task(client)

    task_dir = tmp_path / "outputs" / task_id
    task_dir.mkdir(parents=True, exist_ok=True)
    html_path = task_dir / "report.html"
    html_path.write_text("<html>report</html>", encoding="utf-8")

    of = OutputFile(
        id="file-html",
        task_id=task_id,
        file_type="report",
        filename="paper_AI_report.html",
        file_path=str(html_path),
    )
    db_session.add(of)
    db_session.commit()

    resp = client.get("/api/files/download/file-html")
    assert resp.status_code == 200
    assert b"<html>report</html>" in resp.content
    assert "paper_AI_report.html" in resp.headers.get("content-disposition", "")


def test_download_file_path_traversal(client, db_session, tmp_path):
    from app.db.models import OutputFile
    task_id = _create_task(client)

    # Create a file outside the outputs dir
    outside_file = tmp_path / "uploads" / "secret.txt"
    outside_file.parent.mkdir(parents=True, exist_ok=True)
    outside_file.write_text("secret", encoding="utf-8")

    # DB record with a traversal path
    traversal_path = str(tmp_path / "outputs" / task_id / ".." / ".." / "uploads" / "secret.txt")
    of = OutputFile(
        id="file-traversal",
        task_id=task_id,
        file_type="review_docx",
        filename="secret.txt",
        file_path=traversal_path,
    )
    db_session.add(of)
    db_session.commit()

    resp = client.get("/api/files/download/file-traversal")
    assert resp.status_code == 404


def test_download_file_outside_storage(client, db_session, tmp_path):
    from app.db.models import OutputFile
    task_id = _create_task(client)

    # Create a file completely outside storage/outputs
    outside_file = tmp_path / "elsewhere" / "data.xlsx"
    outside_file.parent.mkdir(parents=True, exist_ok=True)
    outside_file.write_bytes(b"fake-xlsx")

    of = OutputFile(
        id="file-outside",
        task_id=task_id,
        file_type="review_table",
        filename="data.xlsx",
        file_path=str(outside_file),
    )
    db_session.add(of)
    db_session.commit()

    resp = client.get("/api/files/download/file-outside")
    assert resp.status_code == 404


# ---- Task Cancel / Pause / Resume ----

def _set_task_status(db_session, task_id: str, status: str) -> None:
    from app.db.models import ReviewTask
    task = db_session.query(ReviewTask).filter(ReviewTask.id == task_id).first()
    task.status = status
    db_session.commit()


def test_cancel_queued_task_succeeds(client):
    task_id = _create_task(client)
    resp = client.post(f"/api/tasks/{task_id}/cancel")
    assert resp.status_code == 200
    body = resp.json()
    assert body["task_id"] == task_id
    assert body["status"] == "cancelled"


def test_cancel_running_task_succeeds(client, db_session):
    from app.core.enums import TaskStatus
    task_id = _create_task(client)
    _set_task_status(db_session, task_id, TaskStatus.REVIEWING_LANGUAGE.value)
    resp = client.post(f"/api/tasks/{task_id}/cancel")
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"


def test_cancel_paused_task_succeeds(client, db_session):
    from app.core.enums import TaskStatus
    task_id = _create_task(client)
    _set_task_status(db_session, task_id, TaskStatus.PAUSED.value)
    resp = client.post(f"/api/tasks/{task_id}/cancel")
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"


def test_cancel_completed_task_returns_400(client, db_session):
    from app.core.enums import TaskStatus
    task_id = _create_task(client)
    _set_task_status(db_session, task_id, TaskStatus.COMPLETED.value)
    resp = client.post(f"/api/tasks/{task_id}/cancel")
    assert resp.status_code == 400


def test_cancel_failed_task_returns_400(client, db_session):
    from app.core.enums import TaskStatus
    task_id = _create_task(client)
    _set_task_status(db_session, task_id, TaskStatus.FAILED.value)
    resp = client.post(f"/api/tasks/{task_id}/cancel")
    assert resp.status_code == 400


def test_cancel_already_cancelled_returns_400(client, db_session):
    from app.core.enums import TaskStatus
    task_id = _create_task(client)
    _set_task_status(db_session, task_id, TaskStatus.CANCELLED.value)
    resp = client.post(f"/api/tasks/{task_id}/cancel")
    assert resp.status_code == 400


def test_cancel_unknown_task_returns_404(client):
    resp = client.post("/api/tasks/nonexistent-id/cancel")
    assert resp.status_code == 404


def test_cancel_sets_finished_at(client, db_session):
    from app.db.models import ReviewTask
    task_id = _create_task(client)
    resp = client.post(f"/api/tasks/{task_id}/cancel")
    assert resp.status_code == 200
    db_session.expire_all()
    task = db_session.query(ReviewTask).filter(ReviewTask.id == task_id).first()
    assert task.finished_at is not None


def test_pause_queued_task_succeeds(client, db_session):
    from app.db.models import ReviewTask
    task_id = _create_task(client)
    resp = client.post(f"/api/tasks/{task_id}/pause")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "paused"
    db_session.expire_all()
    task = db_session.query(ReviewTask).filter(ReviewTask.id == task_id).first()
    assert task.previous_status == "queued"


def test_pause_running_task_succeeds(client, db_session):
    from app.core.enums import TaskStatus
    from app.db.models import ReviewTask
    task_id = _create_task(client)
    _set_task_status(db_session, task_id, TaskStatus.REVIEWING_LANGUAGE.value)
    resp = client.post(f"/api/tasks/{task_id}/pause")
    assert resp.status_code == 200
    db_session.expire_all()
    task = db_session.query(ReviewTask).filter(ReviewTask.id == task_id).first()
    assert task.status == "paused"
    assert task.previous_status == "reviewing_language"


def test_pause_already_paused_returns_400(client, db_session):
    from app.core.enums import TaskStatus
    task_id = _create_task(client)
    _set_task_status(db_session, task_id, TaskStatus.PAUSED.value)
    resp = client.post(f"/api/tasks/{task_id}/pause")
    assert resp.status_code == 400


def test_pause_completed_task_returns_400(client, db_session):
    from app.core.enums import TaskStatus
    task_id = _create_task(client)
    _set_task_status(db_session, task_id, TaskStatus.COMPLETED.value)
    resp = client.post(f"/api/tasks/{task_id}/pause")
    assert resp.status_code == 400


def test_pause_generating_outputs_returns_400(client, db_session):
    from app.core.enums import TaskStatus
    task_id = _create_task(client)
    _set_task_status(db_session, task_id, TaskStatus.GENERATING_OUTPUTS.value)
    resp = client.post(f"/api/tasks/{task_id}/pause")
    assert resp.status_code == 400


def test_pause_unknown_task_returns_404(client):
    resp = client.post("/api/tasks/nonexistent-id/pause")
    assert resp.status_code == 404


def test_resume_paused_task_succeeds_and_clears_previous_status(client, db_session):
    from app.core.enums import TaskStatus
    from app.db.models import ReviewTask

    task_id = _create_task(client)
    # Simulate: was REVIEWING_LANGUAGE, then paused
    _set_task_status(db_session, task_id, TaskStatus.REVIEWING_LANGUAGE.value)
    pause_resp = client.post(f"/api/tasks/{task_id}/pause")
    assert pause_resp.status_code == 200

    resume_resp = client.post(f"/api/tasks/{task_id}/resume")
    assert resume_resp.status_code == 200
    body = resume_resp.json()
    assert body["status"] == "reviewing_language"

    db_session.expire_all()
    task = db_session.query(ReviewTask).filter(ReviewTask.id == task_id).first()
    assert task.status == "reviewing_language"
    assert task.previous_status is None


def test_resume_non_paused_returns_400(client, db_session):
    from app.core.enums import TaskStatus
    task_id = _create_task(client)
    _set_task_status(db_session, task_id, TaskStatus.REVIEWING_LANGUAGE.value)
    resp = client.post(f"/api/tasks/{task_id}/resume")
    assert resp.status_code == 400


def test_resume_completed_returns_400(client, db_session):
    from app.core.enums import TaskStatus
    task_id = _create_task(client)
    _set_task_status(db_session, task_id, TaskStatus.COMPLETED.value)
    resp = client.post(f"/api/tasks/{task_id}/resume")
    assert resp.status_code == 400


def test_resume_unknown_task_returns_404(client):
    resp = client.post("/api/tasks/nonexistent-id/resume")
    assert resp.status_code == 404


def test_resume_paused_with_no_previous_status_falls_back(client, db_session):
    """If previous_status was somehow None, resume falls back to reviewing_language."""
    from app.core.enums import TaskStatus
    from app.db.models import ReviewTask
    task_id = _create_task(client)
    task = db_session.query(ReviewTask).filter(ReviewTask.id == task_id).first()
    task.status = TaskStatus.PAUSED.value
    task.previous_status = None
    db_session.commit()

    resp = client.post(f"/api/tasks/{task_id}/resume")
    assert resp.status_code == 200
    assert resp.json()["status"] == "reviewing_language"
