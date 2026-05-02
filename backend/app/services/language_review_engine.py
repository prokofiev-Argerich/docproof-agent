from app.core.enums import ParagraphType, ReviewStrength, RiskLevel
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
) -> list[LanguageReviewResult]:
    if client is None:
        client = get_llm_client()

    if glossary is None:
        glossary = []

    results: list[LanguageReviewResult] = []

    for i, para in enumerate(paragraphs):
        if para.paragraph_type != ParagraphType.BODY or not para.should_process:
            continue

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
        except Exception as e:
            result = LanguageReviewResult(
                paragraph_uid=para.uid,
                status="error",
                original_text=para.text,
                risk_level=RiskLevel.LOW,
                error_message=str(e),
            )

        results.append(result)

    return results
