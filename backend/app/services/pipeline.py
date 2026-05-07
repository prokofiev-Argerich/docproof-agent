import re
from collections.abc import Callable
from pathlib import Path

from app.core.config import settings
from app.core.enums import ParagraphType, ReviewMode, TaskStatus
from app.schemas.document import ParsedParagraph
from app.schemas.format import FormatIssue
from app.schemas.logic import (
    DocumentLogicContext,
    GlobalLogicReviewResult,
    RiskCalibrationResult,
    StrictCriticResult,
)
from app.schemas.output import ReviewPipelineResult
from app.schemas.review import LanguageReviewResult
from app.schemas.task import ReviewConfig
from app.services.document_parser import parse_docx
from app.services.format_rule_engine import run_format_checks
from app.services.global_logic_review_engine import run_global_logic_review
from app.services.language_review_engine import run_language_review
from app.services.outline_builder import build_outline
from app.services.output.html_report_generator import generate_html_report
from app.services.output.review_docx_generator import generate_review_docx
from app.services.output.review_table_generator import generate_review_table_xlsx
from app.services.paragraph_classifier import classify_paragraphs, decide_should_process
from app.services.risk_calibrator import calibrate_risks
from app.services.strict_critic_agent import run_strict_critic
from app.services.summarizer import build_summaries


def _make_safe_name(filename: str) -> str:
    name = Path(filename).stem
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)


def run_review_pipeline(
    task_id: str,
    file_path: str,
    original_filename: str,
    config: ReviewConfig,
    progress_callback: Callable[..., None] | None = None,
    control_callback: Callable[[], None] | None = None,
) -> ReviewPipelineResult:
    if config.review_mode == ReviewMode.STRICT_REVIEWER:
        raise NotImplementedError(
            "strict_reviewer mode is not implemented in MVP"
        )

    output_dir = str(
        Path(settings.STORAGE_OUTPUTS_DIR) / task_id
    )
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    paragraphs = parse_docx(file_path)
    paragraphs = classify_paragraphs(paragraphs)
    paragraphs = decide_should_process(paragraphs)

    if control_callback:
        control_callback()

    if progress_callback:
        progress_callback(
            status=TaskStatus.CHECKING_FORMAT.value,
            progress=0.05,
        )

    format_issues: list[FormatIssue] = []
    language_results: list[LanguageReviewResult] = []

    if config.review_mode in (ReviewMode.FORMAT_ONLY, ReviewMode.COMBINED):
        format_issues = run_format_checks(paragraphs)

    if control_callback:
        control_callback()

    if progress_callback:
        progress_callback(
            status=TaskStatus.REVIEWING_LANGUAGE.value,
            progress=0.10,
        )

    if config.review_mode in (ReviewMode.LANGUAGE_ONLY, ReviewMode.COMBINED):
        def _lang_cb(
            processed_chars: int,
            total_chars: int,
            processed_paragraphs: int,
            total_paragraphs: int,
        ) -> None:
            if progress_callback:
                inner = processed_chars / total_chars if total_chars > 0 else 0.0
                progress = 0.10 + 0.80 * inner
                progress_callback(
                    status=TaskStatus.REVIEWING_LANGUAGE.value,
                    progress=progress,
                    processed_chars=processed_chars,
                    total_chars=total_chars,
                    processed_paragraphs=processed_paragraphs,
                    total_paragraphs=total_paragraphs,
                )

        language_results = run_language_review(
            paragraphs,
            review_strength=config.review_strength,
            glossary=config.glossary,
            progress_callback=_lang_cb,
            control_callback=control_callback,
        )

    logic_context: DocumentLogicContext | None = None
    global_logic_result: GlobalLogicReviewResult | None = None
    strict_critic_result: StrictCriticResult | None = None
    risk_calibration_result: RiskCalibrationResult | None = None

    if config.review_mode == ReviewMode.COMBINED:
        outline = build_outline(paragraphs)
        logic_context = build_summaries(paragraphs, outline)
        global_logic_result = run_global_logic_review(logic_context)
        strict_critic_result = run_strict_critic(logic_context, global_logic_result)
        risk_calibration_result = calibrate_risks(
            global_logic_result.issues,
            strict_critic_result.findings,
        )

    safe_name = _make_safe_name(original_filename)

    processable = sum(1 for p in paragraphs if p.should_process)
    skipped = sum(1 for p in paragraphs if not p.should_process)
    need_revision = sum(1 for r in language_results if r.need_revision)

    stats: dict = {
        "total_paragraphs": len(paragraphs),
        "processable_paragraphs": processable,
        "skipped_paragraphs": skipped,
        "format_issue_count": len(format_issues),
        "language_result_count": len(language_results),
        "need_revision_count": need_revision,
        "output_files": [],
    }

    if risk_calibration_result is not None:
        stats["logic_issue_count"] = len(
            risk_calibration_result.calibrated_issues
        )
        stats["strict_finding_count"] = len(
            risk_calibration_result.calibrated_findings
        )
        stats["high_risk_count"] = risk_calibration_result.high_risk_count
        stats["critical_risk_count"] = risk_calibration_result.critical_risk_count

    if control_callback:
        control_callback()

    if progress_callback:
        progress_callback(
            status=TaskStatus.GENERATING_OUTPUTS.value,
            progress=0.95,
        )

    docx_path = generate_review_docx(
        original_file_path=file_path,
        output_dir=output_dir,
        safe_original_name=safe_name,
        paragraphs=paragraphs,
        format_issues=format_issues,
        language_results=language_results,
        global_logic_result=global_logic_result,
        strict_critic_result=strict_critic_result,
        risk_calibration_result=risk_calibration_result,
    )
    stats["output_files"].append(docx_path)

    xlsx_path = generate_review_table_xlsx(
        output_dir=output_dir,
        safe_original_name=safe_name,
        paragraphs=paragraphs,
        format_issues=format_issues,
        language_results=language_results,
        global_logic_result=global_logic_result,
        strict_critic_result=strict_critic_result,
        risk_calibration_result=risk_calibration_result,
    )
    stats["output_files"].append(xlsx_path)

    html_path = generate_html_report(
        output_dir=output_dir,
        safe_original_name=safe_name,
        paragraphs=paragraphs,
        format_issues=format_issues,
        language_results=language_results,
        stats=stats,
        global_logic_result=global_logic_result,
        strict_critic_result=strict_critic_result,
        risk_calibration_result=risk_calibration_result,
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
        logic_context=logic_context,
        global_logic_result=global_logic_result,
        strict_critic_result=strict_critic_result,
        risk_calibration_result=risk_calibration_result,
    )
