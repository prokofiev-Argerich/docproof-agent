from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.document import ParsedParagraph
from app.schemas.format import FormatIssue
from app.schemas.logic import (
    DocumentLogicContext,
    GlobalLogicReviewResult,
    RiskCalibrationResult,
    StrictCriticResult,
)
from app.schemas.review import LanguageReviewResult


class ReviewPipelineResult(BaseModel):
    task_id: str
    original_filename: str
    original_file_path: str

    paragraphs: list[ParsedParagraph] = Field(default_factory=list)
    format_issues: list[FormatIssue] = Field(default_factory=list)
    language_results: list[LanguageReviewResult] = Field(default_factory=list)

    output_dir: str

    stats: dict = Field(default_factory=dict)

    logic_context: DocumentLogicContext | None = None
    global_logic_result: GlobalLogicReviewResult | None = None
    strict_critic_result: StrictCriticResult | None = None
    risk_calibration_result: RiskCalibrationResult | None = None
