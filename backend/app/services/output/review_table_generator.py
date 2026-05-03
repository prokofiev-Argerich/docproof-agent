from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from app.schemas.document import ParsedParagraph
from app.schemas.format import FormatIssue
from app.schemas.logic import (
    GlobalLogicReviewResult,
    RiskCalibrationResult,
    StrictCriticResult,
)
from app.schemas.review import LanguageReviewResult

_HEADER_FILL = PatternFill(start_color="1A3C6E", end_color="1A3C6E", fill_type="solid")
_HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
_WRAP = Alignment(wrap_text=True, vertical="top")


def generate_review_table_xlsx(
    output_dir: str,
    safe_original_name: str,
    paragraphs: list[ParsedParagraph],
    format_issues: list[FormatIssue],
    language_results: list[LanguageReviewResult],
    global_logic_result: GlobalLogicReviewResult | None = None,
    strict_critic_result: StrictCriticResult | None = None,
    risk_calibration_result: RiskCalibrationResult | None = None,
) -> str:
    output_path = str(Path(output_dir) / f"{safe_original_name}_AI_review_table.xlsx")

    wb = Workbook()
    ws = wb.active
    ws.title = "审校明细"

    _write_main_sheet(ws, paragraphs, format_issues, language_results)

    if (
        global_logic_result is not None
        or strict_critic_result is not None
        or risk_calibration_result is not None
    ):
        ws2 = wb.create_sheet("逻辑审查与风险校准")
        _write_phase8_sheet(
            ws2, global_logic_result, strict_critic_result,
            risk_calibration_result,
        )

    wb.save(output_path)
    return output_path


def _set_header(ws, row: int, headers: list[str]) -> None:
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=col_idx, value=header)
        cell.font = _HEADER_FONT
        cell.fill = _HEADER_FILL
        cell.alignment = _WRAP


def _write_main_sheet(
    ws,
    paragraphs: list[ParsedParagraph],
    format_issues: list[FormatIssue],
    language_results: list[LanguageReviewResult],
) -> None:
    headers = [
        "段落ID", "段落类型", "原文", "是否需修改",
        "修改后", "风险等级", "语言问题", "格式问题",
        "修改建议", "修改理由",
    ]
    _set_header(ws, 1, headers)

    lang_map: dict[str, LanguageReviewResult] = {}
    for r in language_results:
        lang_map[r.paragraph_uid] = r

    fmt_map: dict[str, list[FormatIssue]] = {}
    for issue in format_issues:
        uid = issue.paragraph_uid or "global"
        fmt_map.setdefault(uid, []).append(issue)

    row = 2
    for para in paragraphs:
        if not para.should_process:
            continue

        lang = lang_map.get(para.uid)
        fmts = fmt_map.get(para.uid, [])

        lang_issues_str = ""
        if lang and lang.language_issues:
            lang_issues_str = "\n".join(
                f"[{i.severity.value}] {i.issue_type.value}: {i.reason}"
                for i in lang.language_issues
            )

        fmt_str = ""
        if fmts:
            fmt_str = "\n".join(
                f"[{f.severity.value}] {f.issue_name}: {f.suggestion}"
                for f in fmts
            )

        suggestions_str = ""
        reasons_str = ""
        if lang:
            suggestions_str = "\n".join(lang.suggestions) if lang.suggestions else ""
            reasons_str = "\n".join(lang.reasons) if lang.reasons else ""

        values = [
            para.uid,
            para.paragraph_type.value,
            para.text[:500],
            "是" if (lang and lang.need_revision) else "否",
            (lang.revised_text[:500] if lang and lang.revised_text else ""),
            lang.risk_level.value if lang else "low",
            lang_issues_str,
            fmt_str,
            suggestions_str,
            reasons_str,
        ]

        for col_idx, val in enumerate(values, start=1):
            cell = ws.cell(row=row, column=col_idx, value=val)
            cell.alignment = _WRAP

        row += 1

    ws.column_dimensions["A"].width = 12
    ws.column_dimensions["B"].width = 10
    ws.column_dimensions["C"].width = 40
    ws.column_dimensions["D"].width = 10
    ws.column_dimensions["E"].width = 40
    ws.column_dimensions["F"].width = 10
    ws.column_dimensions["G"].width = 30
    ws.column_dimensions["H"].width = 30
    ws.column_dimensions["I"].width = 30
    ws.column_dimensions["J"].width = 30


def _write_phase8_sheet(
    ws,
    global_logic_result: GlobalLogicReviewResult | None,
    strict_critic_result: StrictCriticResult | None,
    risk_calibration_result: RiskCalibrationResult | None,
) -> None:
    headers = [
        "来源", "类型", "标题", "严重程度",
        "描述/批评", "建议",
    ]
    _set_header(ws, 1, headers)

    row = 2

    if global_logic_result is not None:
        for issue in global_logic_result.issues:
            values = [
                "全局逻辑审查",
                issue.issue_type,
                issue.title,
                issue.severity.value,
                issue.description,
                issue.suggestion,
            ]
            for col_idx, val in enumerate(values, start=1):
                cell = ws.cell(row=row, column=col_idx, value=val)
                cell.alignment = _WRAP
            row += 1

    if strict_critic_result is not None:
        for finding in strict_critic_result.findings:
            values = [
                "严格审稿人",
                finding.finding_type,
                finding.title,
                finding.severity.value,
                finding.critique,
                finding.recommendation,
            ]
            for col_idx, val in enumerate(values, start=1):
                cell = ws.cell(row=row, column=col_idx, value=val)
                cell.alignment = _WRAP
            row += 1

    if risk_calibration_result is not None:
        for ci in risk_calibration_result.calibrated_issues:
            values = [
                "风险校准(逻辑)",
                ci.issue_type,
                ci.title,
                ci.severity.value,
                ci.description,
                ci.suggestion,
            ]
            for col_idx, val in enumerate(values, start=1):
                cell = ws.cell(row=row, column=col_idx, value=val)
                cell.alignment = _WRAP
            row += 1

        for cf in risk_calibration_result.calibrated_findings:
            values = [
                "风险校准(审稿)",
                cf.finding_type,
                cf.title,
                cf.severity.value,
                cf.critique,
                cf.recommendation,
            ]
            for col_idx, val in enumerate(values, start=1):
                cell = ws.cell(row=row, column=col_idx, value=val)
                cell.alignment = _WRAP
            row += 1

    ws.column_dimensions["A"].width = 15
    ws.column_dimensions["B"].width = 15
    ws.column_dimensions["C"].width = 25
    ws.column_dimensions["D"].width = 10
    ws.column_dimensions["E"].width = 50
    ws.column_dimensions["F"].width = 40
