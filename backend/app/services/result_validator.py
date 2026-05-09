from app.core.enums import RiskLevel
from app.schemas.review import LanguageReviewInput, LanguageReviewResult


def validate_language_review_result(
    result: LanguageReviewResult,
    input_data: LanguageReviewInput,
) -> LanguageReviewResult:
    if result.paragraph_uid != input_data.paragraph_uid:
        result.paragraph_uid = input_data.paragraph_uid

    if not result.original_text:
        result.original_text = input_data.current_text

    if result.need_revision and not result.revised_text:
        result.revised_text = result.original_text
        result.error_message = "revised_text was empty for need_revision=true; filled with original_text"

    if result.need_revision and not result.language_issues:
        result.error_message = (
            (result.error_message or "")
            + "; need_revision=true but language_issues is empty"
        )

    try:
        RiskLevel(result.risk_level)
    except ValueError:
        result.risk_level = RiskLevel.LOW
        result.error_message = (result.error_message or "") + "; invalid risk_level reset to low"

    return result
