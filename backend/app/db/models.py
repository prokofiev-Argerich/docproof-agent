import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    ForeignKey,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.utcnow()


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    paragraph_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    word_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    has_formula: Mapped[bool] = mapped_column(Boolean, default=False)
    has_table: Mapped[bool] = mapped_column(Boolean, default=False)
    has_image: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ReviewTask(Base):
    __tablename__ = "review_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    document_id: Mapped[str] = mapped_column(String(36), ForeignKey("documents.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="created")
    previous_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    review_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    review_strength: Mapped[str] = mapped_column(String(32), nullable=False)
    split_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="paragraph")
    formula_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="skip")
    output_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="appendix")
    style_template_id: Mapped[str] = mapped_column(String(64), nullable=False, default="academic_cn")
    total_paragraphs: Mapped[int] = mapped_column(Integer, default=0)
    processed_paragraphs: Mapped[int] = mapped_column(Integer, default=0)
    skipped_paragraphs: Mapped[int] = mapped_column(Integer, default=0)
    failed_paragraphs: Mapped[int] = mapped_column(Integer, default=0)
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    total_chars: Mapped[int] = mapped_column(Integer, default=0)
    processed_chars: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Paragraph(Base):
    __tablename__ = "paragraphs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    task_id: Mapped[str] = mapped_column(String(36), ForeignKey("review_tasks.id"), nullable=False)
    paragraph_index: Mapped[int] = mapped_column(Integer, nullable=False)
    paragraph_uid: Mapped[str] = mapped_column(String(16), nullable=False)
    section_title: Mapped[str | None] = mapped_column(Text, nullable=True)
    chapter_title: Mapped[str | None] = mapped_column(Text, nullable=True)
    paragraph_type: Mapped[str] = mapped_column(String(32), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    style_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    has_formula: Mapped[bool] = mapped_column(Boolean, default=False)
    has_table: Mapped[bool] = mapped_column(Boolean, default=False)
    has_image: Mapped[bool] = mapped_column(Boolean, default=False)
    should_process: Mapped[bool] = mapped_column(Boolean, default=False)
    skip_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class ReviewResult(Base):
    __tablename__ = "review_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    task_id: Mapped[str] = mapped_column(String(36), ForeignKey("review_tasks.id"), nullable=False)
    paragraph_id: Mapped[str] = mapped_column(String(36), ForeignKey("paragraphs.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    need_revision: Mapped[bool] = mapped_column(Boolean, default=False)
    revised_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    language_issues: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    local_logic_issues: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    suggestions: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    reasons: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, default="low")
    llm_model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class FormatIssueRecord(Base):
    __tablename__ = "format_issues"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    task_id: Mapped[str] = mapped_column(String(36), ForeignKey("review_tasks.id"), nullable=False)
    paragraph_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("paragraphs.id"), nullable=True)
    issue_type: Mapped[str] = mapped_column(String(32), nullable=False, default="format")
    issue_name: Mapped[str] = mapped_column(String(128), nullable=False)
    actual_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    expected_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    suggestion: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class OutputFile(Base):
    __tablename__ = "output_files"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    task_id: Mapped[str] = mapped_column(String(36), ForeignKey("review_tasks.id"), nullable=False)
    file_type: Mapped[str] = mapped_column(String(32), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
