from __future__ import annotations

from pydantic import BaseModel, Field

from app.core.enums import RiskLevel


class HeadingNode(BaseModel):
    paragraph_uid: str
    paragraph_index: int
    text: str
    level: int
    style_name: str | None = None
    children: list[HeadingNode] = Field(default_factory=list)
    body_paragraph_uids: list[str] = Field(default_factory=list)


class DocumentOutline(BaseModel):
    roots: list[HeadingNode] = Field(default_factory=list)
    heading_count: int = 0
    max_depth: int = 0


class ParagraphSummaryItem(BaseModel):
    paragraph_uid: str
    summary: str
    word_count: int = 0


class SectionSummary(BaseModel):
    heading_uid: str
    heading_text: str
    level: int
    summary: str
    paragraph_count: int = 0
    key_claims: list[str] = Field(default_factory=list)


class ChapterSummary(BaseModel):
    heading_uid: str
    heading_text: str
    summary: str
    section_count: int = 0
    key_claims: list[str] = Field(default_factory=list)


class DocumentLogicContext(BaseModel):
    outline: DocumentOutline = Field(default_factory=DocumentOutline)
    paragraph_summaries: list[ParagraphSummaryItem] = Field(default_factory=list)
    section_summaries: list[SectionSummary] = Field(default_factory=list)
    chapter_summaries: list[ChapterSummary] = Field(default_factory=list)
    document_summary: str = ""


class LogicIssue(BaseModel):
    issue_type: str
    title: str
    description: str
    evidence: list[str] = Field(default_factory=list)
    suggestion: str
    severity: RiskLevel = RiskLevel.MEDIUM
    related_heading_uid: str | None = None
    related_paragraph_uids: list[str] = Field(default_factory=list)


class GlobalLogicReviewResult(BaseModel):
    status: str = "success"
    issues: list[LogicIssue] = Field(default_factory=list)
    summary: str = ""


class StrictCriticFinding(BaseModel):
    finding_type: str
    title: str
    critique: str
    evidence: list[str] = Field(default_factory=list)
    recommendation: str
    severity: RiskLevel = RiskLevel.MEDIUM
    confidence: float = 0.7
    related_issue_types: list[str] = Field(default_factory=list)
    related_heading_uid: str | None = None
    related_paragraph_uids: list[str] = Field(default_factory=list)


class StrictCriticResult(BaseModel):
    status: str = "success"
    findings: list[StrictCriticFinding] = Field(default_factory=list)
    summary: str = ""


class RiskCalibrationResult(BaseModel):
    status: str = "success"
    calibrated_issues: list[LogicIssue] = Field(default_factory=list)
    calibrated_findings: list[StrictCriticFinding] = Field(default_factory=list)
    high_risk_count: int = 0
    critical_risk_count: int = 0
    summary: str = ""
