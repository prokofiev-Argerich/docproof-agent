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
    os.makedirs(str(tmp_path / "uploads"), exist_ok=True)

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
    assert body["status"] == "created"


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
    assert body["status"] == "created"
    assert body["total_paragraphs"] == 0
    assert body["processed_paragraphs"] == 0
    assert body["skipped_paragraphs"] == 0
    assert body["failed_paragraphs"] == 0
    assert body["progress"] == 0.0
