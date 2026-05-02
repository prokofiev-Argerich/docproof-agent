from pydantic import BaseModel

from app.core.enums import ParagraphType


class ParagraphSummary(BaseModel):
    uid: str
    index: int
    text: str
    paragraph_type: ParagraphType
    should_process: bool
    skip_reason: str | None = None
