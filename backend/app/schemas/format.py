from pydantic import BaseModel

from app.core.enums import RiskLevel


class FormatIssue(BaseModel):
    paragraph_uid: str | None = None
    issue_type: str = "format"
    issue_name: str
    actual_value: str | None = None
    expected_value: str | None = None
    severity: RiskLevel
    suggestion: str
