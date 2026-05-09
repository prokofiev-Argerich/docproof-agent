from collections.abc import Callable

from app.core.enums import ParagraphType, ReviewStrength, RiskLevel
from app.core.exceptions import TaskCancelled
from app.schemas.document import ParsedParagraph
from app.schemas.review import LanguageReviewInput, LanguageReviewResult
from app.services.llm.base import LLMClient
from app.services.llm.factory import get_llm_client
from app.services.result_validator import validate_language_review_result


def run_language_review(
    paragraphs: list[ParsedParagraph],
    review_strength: ReviewStrength = ReviewStrength.STANDARD,
    glossary: list[str] | None = None,
    client: LLMClient | None = None,
    progress_callback: Callable[[int, int, int, int], None] | None = None,
    control_callback: Callable[[], None] | None = None,
) -> list[LanguageReviewResult]:
    if client is None:
        client = get_llm_client()

    if glossary is None:
        glossary = []

    body_paragraphs = [
        p for p in paragraphs
        if p.paragraph_type == ParagraphType.BODY and p.should_process
    ]
    total_chars = sum(len(p.text or "") for p in body_paragraphs)
    total_paragraphs = len(body_paragraphs)
    processed_chars = 0
    processed_paragraphs = 0

    results: list[LanguageReviewResult] = []

    for i, para in enumerate(paragraphs):
        if para.paragraph_type != ParagraphType.BODY or not para.should_process:
            continue

        if control_callback:
            control_callback()

        prev_text = None
        for j in range(i - 1, -1, -1):
            if paragraphs[j].text.strip():
                prev_text = paragraphs[j].text
                break

        next_text = None
        for j in range(i + 1, len(paragraphs)):
            if paragraphs[j].text.strip():
                next_text = paragraphs[j].text
                break

        input_data = LanguageReviewInput(
            paragraph_uid=para.uid,
            paragraph_type=para.paragraph_type,
            current_text=para.text,
            previous_text=prev_text,
            next_text=next_text,
            glossary=glossary,
            protected_terms=[],
            review_strength=review_strength,
        )

        try:
            result = client.review_language(input_data)
            result = validate_language_review_result(result, input_data)
        except TaskCancelled:
            raise
        except Exception as e:
            result = LanguageReviewResult(
                paragraph_uid=para.uid,
                status="error",
                original_text=para.text,
                risk_level=RiskLevel.LOW,
                error_message=str(e),
            )

        results.append(result)

        processed_chars += len(para.text or "")
        processed_paragraphs += 1
        if progress_callback:
            progress_callback(processed_chars, total_chars, processed_paragraphs, total_paragraphs)

    return results
