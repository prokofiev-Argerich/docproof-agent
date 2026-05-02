from pathlib import Path

from openpyxl import Workbook

from app.schemas.document import ParsedParagraph
from app.schemas.format import FormatIssue
from app.schemas.review import LanguageReviewResult


HEADERS = [
    "paragraph_uid",
    "paragraph_index",
    "paragraph_type",
    "should_process",
    "skip_reason",
    "has_formula",
    "original_text",
    "revised_text",
    "language_issue_types",
    "language_suggestions",
    "language_reasons",
    "format_issue_names",
    "format_suggestions",
    "risk_level",
    "status",
]


def generate_review_table_xlsx(
    output_dir: str,
    safe_original_name: str,
    paragraphs: list[ParsedParagraph],
    format_issues: list[FormatIssue],
    language_results: list[LanguageReviewResult],
) -> str:
    output_path = str(Path(output_dir) / f"{safe_original_name}_AI_review_table.xlsx")

    lang_map: dict[str, LanguageReviewResult] = {}
    for r in language_results:
        lang_map[r.paragraph_uid] = r

    fmt_map: dict[str, list[FormatIssue]] = {}
    for issue in format_issues:
        uid = issue.paragraph_uid or "global"
        fmt_map.setdefault(uid, []).append(issue)

    wb = Workbook()
    ws = wb.active
    ws.title = "审校对照表"

    ws.append(HEADERS)

    for para in paragraphs:
        uid = para.uid
        lang = lang_map.get(uid)
        fmts = fmt_map.get(uid, [])

        revised_text = ""
        issue_types = ""
        lang_suggestions = ""
        lang_reasons = ""
        risk_level = ""
        status = ""

        if lang:
            revised_text = lang.revised_text or ""
            issue_types = "; ".join(i.issue_type.value for i in lang.language_issues)
            lang_suggestions = "; ".join(lang.suggestions)
            lang_reasons = "; ".join(lang.reasons)
            risk_level = lang.risk_level.value
            status = lang.status

        fmt_names = "; ".join(f.issue_name for f in fmts)
        fmt_suggestions = "; ".join(f.suggestion for f in fmts)

        if not risk_level and fmts:
            risk_level = max(fmts, key=lambda f: _risk_order(f.severity.value)).severity.value

        row = [
            uid,
            para.index,
            para.paragraph_type.value,
            str(para.should_process),
            para.skip_reason or "",
            str(para.has_formula),
            para.text,
            revised_text,
            issue_types,
            lang_suggestions,
            lang_reasons,
            fmt_names,
            fmt_suggestions,
            risk_level,
            status,
        ]
        ws.append(row)

    wb.save(output_path)
    return output_path


_RISK_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3, "skip": -1}


def _risk_order(level: str) -> int:
    return _RISK_ORDER.get(level, 0)
