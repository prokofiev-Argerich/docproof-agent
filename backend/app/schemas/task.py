from pydantic import BaseModel, Field

from app.core.enums import FormulaMode, ReviewMode, ReviewStrength


class ReviewConfig(BaseModel):
    review_mode: ReviewMode = ReviewMode.COMBINED
    review_strength: ReviewStrength = ReviewStrength.STANDARD
    split_mode: str = "paragraph"
    formula_mode: FormulaMode = FormulaMode.SKIP
    output_mode: str = "appendix"
    style_template_id: str = "academic_cn"
    glossary: list[str] = Field(default_factory=list)


class TaskCreateRequest(BaseModel):
    document_id: str
    review_mode: ReviewMode = ReviewMode.COMBINED
    review_strength: ReviewStrength = ReviewStrength.STANDARD
    split_mode: str = "paragraph"
    formula_mode: FormulaMode = FormulaMode.SKIP
    output_mode: str = "appendix"
    style_template_id: str = "academic_cn"
    glossary: list[str] = Field(default_factory=list)


class TaskStatusResponse(BaseModel):
    task_id: str
    status: str
    total_paragraphs: int = 0
    processed_paragraphs: int = 0
    skipped_paragraphs: int = 0
    failed_paragraphs: int = 0
    progress: float = 0.0


class UploadResponse(BaseModel):
    document_id: str
    filename: str
    file_size: int
