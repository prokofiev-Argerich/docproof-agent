from __future__ import annotations

from collections import Counter
from pathlib import Path

from app.core.enums import ParagraphType
from app.schemas.document import ParsedParagraph
from app.schemas.format import FormatIssue
from app.schemas.logic import (
    GlobalLogicReviewResult,
    RiskCalibrationResult,
    StrictCriticResult,
)
from app.schemas.review import LanguageReviewResult


def generate_html_report(
    output_dir: str,
    safe_original_name: str,
    paragraphs: list[ParsedParagraph],
    format_issues: list[FormatIssue],
    language_results: list[LanguageReviewResult],
    stats: dict,
    global_logic_result: GlobalLogicReviewResult | None = None,
    strict_critic_result: StrictCriticResult | None = None,
    risk_calibration_result: RiskCalibrationResult | None = None,
) -> str:
    output_path = str(Path(output_dir) / f"{safe_original_name}_AI_report.html")

    formula_count = sum(1 for p in paragraphs if p.paragraph_type == ParagraphType.FORMULA)

    risk_counter = Counter(r.risk_level.value for r in language_results)
    fmt_severity_counter = Counter(i.severity.value for i in format_issues)

    need_revision_results = [r for r in language_results if r.need_revision]
    high_risk_results = [
        r for r in language_results
        if r.risk_level.value in ("high", "critical")
    ]
    top_items = (high_risk_results + need_revision_results)[:20]
    seen_uids: set[str] = set()
    deduped_top: list[LanguageReviewResult] = []
    for r in top_items:
        if r.paragraph_uid not in seen_uids:
            seen_uids.add(r.paragraph_uid)
            deduped_top.append(r)
        if len(deduped_top) >= 20:
            break

    html = _build_html(
        safe_original_name=safe_original_name,
        stats=stats,
        formula_count=formula_count,
        risk_counter=risk_counter,
        fmt_severity_counter=fmt_severity_counter,
        top_results=deduped_top,
        global_logic_result=global_logic_result,
        strict_critic_result=strict_critic_result,
        risk_calibration_result=risk_calibration_result,
    )

    Path(output_path).write_text(html, encoding="utf-8")
    return output_path


def _build_html(
    safe_original_name: str,
    stats: dict,
    formula_count: int,
    risk_counter: Counter,
    fmt_severity_counter: Counter,
    top_results: list[LanguageReviewResult],
    global_logic_result: GlobalLogicReviewResult | None = None,
    strict_critic_result: StrictCriticResult | None = None,
    risk_calibration_result: RiskCalibrationResult | None = None,
) -> str:
    top_rows = ""
    for r in top_results:
        issues_str = ", ".join(i.issue_type.value for i in r.language_issues) if r.language_issues else "-"
        orig = _esc(r.original_text[:100] + "..." if len(r.original_text) > 100 else r.original_text)
        rev = ""
        if r.revised_text:
            rev = _esc(r.revised_text[:100] + "..." if len(r.revised_text) > 100 else r.revised_text)
        top_rows += (
            f"<tr>"
            f"<td>{_esc(r.paragraph_uid)}</td>"
            f"<td>{_esc(r.risk_level.value)}</td>"
            f"<td>{_esc(issues_str)}</td>"
            f"<td>{orig}</td>"
            f"<td>{rev}</td>"
            f"</tr>\n"
        )

    risk_rows = ""
    for level in ("low", "medium", "high", "critical"):
        count = risk_counter.get(level, 0)
        risk_rows += f"<tr><td>{level}</td><td>{count}</td></tr>\n"

    fmt_rows = ""
    for sev in ("low", "medium", "high", "critical"):
        count = fmt_severity_counter.get(sev, 0)
        if count > 0:
            fmt_rows += f"<tr><td>{sev}</td><td>{count}</td></tr>\n"

    phase8_html = _build_phase8_html(
        global_logic_result, strict_critic_result, risk_calibration_result,
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>{_esc(safe_original_name)} - AI 审校报告</title>
<style>
body {{ font-family: "Microsoft YaHei", "Segoe UI", sans-serif; margin: 2em; color: #333; }}
h1 {{ color: #1a3c6e; border-bottom: 2px solid #1a3c6e; padding-bottom: 0.3em; }}
h2 {{ color: #2a5a8e; margin-top: 1.5em; }}
h3 {{ color: #3a6a9e; margin-top: 1em; }}
table {{ border-collapse: collapse; width: 100%; margin: 1em 0; }}
th, td {{ border: 1px solid #ccc; padding: 8px 12px; text-align: left; }}
th {{ background: #f0f4f8; }}
tr:nth-child(even) {{ background: #fafafa; }}
.stat-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1em; margin: 1em 0; }}
.stat-card {{ background: #f0f4f8; border-radius: 8px; padding: 1em; text-align: center; }}
.stat-card .num {{ font-size: 2em; font-weight: bold; color: #1a3c6e; }}
.stat-card .label {{ color: #666; }}
</style>
</head>
<body>
<h1>{_esc(safe_original_name)} - AI 审校报告</h1>

<h2>文档概览</h2>
<div class="stat-grid">
<div class="stat-card"><div class="num">{stats.get('total_paragraphs', 0)}</div><div class="label">总段落数</div></div>
<div class="stat-card"><div class="num">{stats.get('processable_paragraphs', 0)}</div><div class="label">可处理段落数</div></div>
<div class="stat-card"><div class="num">{stats.get('skipped_paragraphs', 0)}</div><div class="label">跳过段落数</div></div>
<div class="stat-card"><div class="num">{formula_count}</div><div class="label">公式段数量</div></div>
<div class="stat-card"><div class="num">{stats.get('format_issue_count', 0)}</div><div class="label">格式问题数量</div></div>
<div class="stat-card"><div class="num">{stats.get('language_result_count', 0)}</div><div class="label">语言审校结果数量</div></div>
<div class="stat-card"><div class="num">{stats.get('need_revision_count', 0)}</div><div class="label">需修改段落数</div></div>
</div>

<h2>风险等级统计（语言审校）</h2>
<table>
<tr><th>风险等级</th><th>数量</th></tr>
{risk_rows}
</table>

<h2>格式问题严重程度统计</h2>
<table>
<tr><th>严重程度</th><th>数量</th></tr>
{fmt_rows if fmt_rows else "<tr><td colspan='2'>无格式问题</td></tr>"}
</table>

<h2>高风险 / 需修改段落（前 20 个）</h2>
<table>
<tr><th>段落 ID</th><th>风险等级</th><th>问题类型</th><th>原文</th><th>修改后</th></tr>
{top_rows if top_rows else "<tr><td colspan='5'>无需修改的段落</td></tr>"}
</table>

{phase8_html}
</body>
</html>"""


def _build_phase8_html(
    global_logic_result: GlobalLogicReviewResult | None,
    strict_critic_result: StrictCriticResult | None,
    risk_calibration_result: RiskCalibrationResult | None,
) -> str:
    if (
        global_logic_result is None
        and strict_critic_result is None
        and risk_calibration_result is None
    ):
        return ""

    parts: list[str] = []

    if global_logic_result is not None and global_logic_result.issues:
        rows = ""
        for issue in global_logic_result.issues:
            rows += (
                f"<tr>"
                f"<td>{_esc(issue.issue_type)}</td>"
                f"<td>{_esc(issue.title)}</td>"
                f"<td>{_esc(issue.description)}</td>"
                f"<td>{_esc(issue.severity.value)}</td>"
                f"<td>{_esc(issue.suggestion)}</td>"
                f"</tr>\n"
            )
        parts.append(
            f'<h2>结构逻辑审查</h2>\n'
            f'<p>{_esc(global_logic_result.summary)}</p>\n'
            f'<table>\n'
            f'<tr><th>问题类型</th><th>标题</th>'
            f'<th>描述</th><th>严重程度</th><th>建议</th></tr>\n'
            f'{rows}</table>'
        )

    if strict_critic_result is not None and strict_critic_result.findings:
        rows = ""
        for f in strict_critic_result.findings:
            rows += (
                f"<tr>"
                f"<td>{_esc(f.finding_type)}</td>"
                f"<td>{_esc(f.title)}</td>"
                f"<td>{_esc(f.critique)}</td>"
                f"<td>{_esc(f.severity.value)}</td>"
                f"<td>{_esc(f.recommendation)}</td>"
                f"</tr>\n"
            )
        parts.append(
            f'<h2>严格审稿人意见</h2>\n'
            f'<p>{_esc(strict_critic_result.summary)}</p>\n'
            f'<table>\n'
            f'<tr><th>类型</th><th>标题</th>'
            f'<th>批评</th><th>严重程度</th><th>建议</th></tr>\n'
            f'{rows}</table>'
        )

    if risk_calibration_result is not None:
        parts.append(
            f'<h2>风险校准摘要</h2>\n'
            f'<p>{_esc(risk_calibration_result.summary)}</p>\n'
            f'<p>高风险: {risk_calibration_result.high_risk_count}，'
            f'严重风险: {risk_calibration_result.critical_risk_count}</p>'
        )

    return "\n".join(parts)


def _esc(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
