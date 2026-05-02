import re
from pathlib import Path

from app.core.enums import ParagraphType, ReviewMode
from app.schemas.document import ParsedParagraph
from app.schemas.format import FormatIssue
from app.schemas.output import ReviewPipelineResult
from app.schemas.review import LanguageReviewResult
from app.schemas.task import ReviewConfig
from app.services.document_parser import parse_docx
from app.services.format_rule_engine import run_format_checks
from app.services.language_review_engine import run_language_review
from app.services.output.html_report_generator import generate_html_report
from app.services.output.review_docx_generator import generate_review_docx
from app.services.output.review_table_generator import generate_review_table_xlsx
from app.services.paragraph_classifier import classify_paragraphs, decide_should_process


def _make_safe_name(filename: str) -> str:
    name = Path(filename).stem
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)


def run_review_pipeline(
    task_id: str,
    file_path: str,
    original_filename: str,
    config: ReviewConfig,
) -> ReviewPipelineResult:
    if config.review_mode == ReviewMode.STRICT_REVIEWER:
        raise NotImplementedError(
            "strict_reviewer mode is not implemented in MVP"
        )

    output_dir = str(
        Path("storage") / "outputs" / task_id
    )
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    paragraphs = parse_docx(file_path)
    paragraphs = classify_paragraphs(paragraphs)
    paragraphs = decide_should_process(paragraphs)

    format_issues: list[FormatIssue] = []
    language_results: list[LanguageReviewResult] = []

    if config.review_mode in (ReviewMode.FORMAT_ONLY, ReviewMode.COMBINED):
        format_issues = run_format_checks(paragraphs)

    if config.review_mode in (ReviewMode.LANGUAGE_ONLY, ReviewMode.COMBINED):
        language_results = run_language_review(
            paragraphs,
            review_strength=config.review_strength,
            glossary=config.glossary,
        )

    safe_name = _make_safe_name(original_filename)

    processable = sum(1 for p in paragraphs if p.should_process)
    skipped = sum(1 for p in paragraphs if not p.should_process)
    need_revision = sum(1 for r in language_results if r.need_revision)

    stats = {
        "total_paragraphs": len(paragraphs),
        "processable_paragraphs": processable,
        "skipped_paragraphs": skipped,
        "format_issue_count": len(format_issues),
        "language_result_count": len(language_results),
        "need_revision_count": need_revision,
        "output_files": [],
    }

    docx_path = generate_review_docx(
        original_file_path=file_path,
        output_dir=output_dir,
        safe_original_name=safe_name,
        paragraphs=paragraphs,
        format_issues=format_issues,
        language_results=language_results,
    )
    stats["output_files"].append(docx_path)

    xlsx_path = generate_review_table_xlsx(
        output_dir=output_dir,
        safe_original_name=safe_name,
        paragraphs=paragraphs,
        format_issues=format_issues,
        language_results=language_results,
    )
    stats["output_files"].append(xlsx_path)

    html_path = generate_html_report(
        output_dir=output_dir,
        safe_original_name=safe_name,
        paragraphs=paragraphs,
        format_issues=format_issues,
        language_results=language_results,
        stats=stats,
    )
    stats["output_files"].append(html_path)

    return ReviewPipelineResult(
        task_id=task_id,
        original_filename=original_filename,
        original_file_path=file_path,
        paragraphs=paragraphs,
        format_issues=format_issues,
        language_results=language_results,
        output_dir=output_dir,
        stats=stats,
    )
