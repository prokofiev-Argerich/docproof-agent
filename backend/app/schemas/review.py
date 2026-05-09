from pydantic import BaseModel, Field, PrivateAttr

from app.core.enums import LanguageIssueType, ParagraphType, ReviewStrength, RiskLevel


class LanguageReviewInput(BaseModel):
    paragraph_uid: str
    paragraph_type: ParagraphType

    current_text: str
    previous_text: str | None = None
    next_text: str | None = None

    glossary: list[str] = Field(default_factory=list)
    protected_terms: list[str] = Field(default_factory=list)

    review_strength: ReviewStrength = ReviewStrength.STANDARD


class LanguageIssue(BaseModel):
    issue_type: LanguageIssueType
    original_phrase: str | None = None
    suggested_phrase: str | None = None
    reason: str
    severity: RiskLevel


class StyleScore(BaseModel):
    academic_tone: int | None = None
    conciseness: int | None = None
    clarity: int | None = None
    logical_coherence: int | None = None


class LanguageReviewResult(BaseModel):
    paragraph_uid: str
    status: str
    need_revision: bool = False

    original_text: str
    revised_text: str | None = None

    language_issues: list[LanguageIssue] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)

    style_score: StyleScore | None = None
    risk_level: RiskLevel = RiskLevel.LOW

    error_message: str | None = None

    _usage_metadata: dict | None = PrivateAttr(default=None)
