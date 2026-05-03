"""Phase 8C: Risk calibrator for LogicIssue and StrictCriticFinding.

Calibrates severity levels by cross-referencing issues from the
global_logic_review_engine with findings from the strict_critic_agent.
Uses model_copy(update=...) to produce new instances without mutating inputs.

This is a standalone module -- it does not modify the pipeline, output
generators, or any other existing service.
"""

from __future__ import annotations

from app.core.enums import RiskLevel
from app.schemas.logic import (
    LogicIssue,
    RiskCalibrationResult,
    StrictCriticFinding,
)

# ---------------------------------------------------------------------------
# Severity ordering helpers
# ---------------------------------------------------------------------------

_SEVERITY_ORDER: list[RiskLevel] = [
    RiskLevel.LOW,
    RiskLevel.MEDIUM,
    RiskLevel.HIGH,
    RiskLevel.CRITICAL,
]

# Issue types that are structurally important and should NOT be downgraded
# by the standalone_cap rule even without finding corroboration.
_PROTECTED_ISSUE_TYPES: frozenset[str] = frozenset({
    "overstrong_conclusion",
    "missing_introduction",
    "missing_conclusion",
    "missing_evidence_section",
})


def _severity_index(level: RiskLevel) -> int:
    """Return the index in _SEVERITY_ORDER, or -1 for SKIP."""
    try:
        return _SEVERITY_ORDER.index(level)
    except ValueError:
        return -1


def _upgrade_severity(current: RiskLevel) -> RiskLevel:
    """Move severity one step up. CRITICAL is the ceiling."""
    idx = _severity_index(current)
    if idx < 0 or idx >= len(_SEVERITY_ORDER) - 1:
        return current
    return _SEVERITY_ORDER[idx + 1]


def _downgrade_severity(current: RiskLevel) -> RiskLevel:
    """Move severity one step down. LOW is the floor."""
    idx = _severity_index(current)
    if idx <= 0:
        return current
    return _SEVERITY_ORDER[idx - 1]


# ---------------------------------------------------------------------------
# Issue calibration
# ---------------------------------------------------------------------------


def _calibrate_issues(
    issues: list[LogicIssue],
    findings: list[StrictCriticFinding],
) -> list[LogicIssue]:
    """Calibrate issue severities based on finding corroboration."""
    # Build a set of (issue_type) that are corroborated by high-confidence findings
    corroborated_types: set[str] = set()
    for f in findings:
        if f.confidence >= 0.8:
            corroborated_types.update(f.related_issue_types)

    calibrated: list[LogicIssue] = []
    for issue in issues:
        # Skip SKIP-level issues
        if issue.severity == RiskLevel.SKIP:
            calibrated.append(issue.model_copy())
            continue

        new_severity = issue.severity

        # Rule 1: corroboration_upgrade
        if issue.issue_type in corroborated_types:
            new_severity = _upgrade_severity(new_severity)

        # Rule 2: standalone_cap -- only for non-protected issue types
        elif (
            issue.severity == RiskLevel.HIGH
            and issue.issue_type not in _PROTECTED_ISSUE_TYPES
        ):
            new_severity = _downgrade_severity(issue.severity)

        # Rule 3: pass_through -- keep as-is

        if new_severity != issue.severity:
            calibrated.append(issue.model_copy(update={"severity": new_severity}))
        else:
            calibrated.append(issue.model_copy())

    return calibrated


# ---------------------------------------------------------------------------
# Finding calibration
# ---------------------------------------------------------------------------


def _calibrate_findings(
    findings: list[StrictCriticFinding],
) -> list[StrictCriticFinding]:
    """Calibrate finding severities based on confidence."""
    calibrated: list[StrictCriticFinding] = []
    for f in findings:
        # Skip SKIP-level findings
        if f.severity == RiskLevel.SKIP:
            calibrated.append(f.model_copy())
            continue

        new_severity = f.severity

        # Rule 1: low_confidence_cap
        if f.confidence < 0.5 and _severity_index(f.severity) > _severity_index(RiskLevel.MEDIUM):
            new_severity = RiskLevel.MEDIUM

        # Rule 2: high_confidence_boost
        elif f.confidence >= 0.9 and f.severity == RiskLevel.MEDIUM:
            new_severity = RiskLevel.HIGH

        # Rule 3: pass_through

        if new_severity != f.severity:
            calibrated.append(f.model_copy(update={"severity": new_severity}))
        else:
            calibrated.append(f.model_copy())

    return calibrated


# ---------------------------------------------------------------------------
# Summary builder
# ---------------------------------------------------------------------------


def _build_calibration_summary(
    cal_issues: list[LogicIssue],
    cal_findings: list[StrictCriticFinding],
) -> str:
    high = sum(
        1 for item in (*cal_issues, *cal_findings)
        if item.severity == RiskLevel.HIGH
    )
    critical = sum(
        1 for item in (*cal_issues, *cal_findings)
        if item.severity == RiskLevel.CRITICAL
    )
    total = len(cal_issues) + len(cal_findings)
    return (
        f"风险校准完成：共 {total} 个问题，"
        f"其中高风险 {high} 个，严重风险 {critical} 个。"
    )


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def calibrate_risks(
    issues: list[LogicIssue],
    findings: list[StrictCriticFinding],
) -> RiskCalibrationResult:
    """Calibrate risk levels for issues and findings."""
    if not issues and not findings:
        return RiskCalibrationResult(
            summary="无需校准：输入为空。",
        )

    cal_issues = _calibrate_issues(issues, findings)
    cal_findings = _calibrate_findings(findings)

    high_count = sum(
        1 for item in (*cal_issues, *cal_findings)
        if item.severity == RiskLevel.HIGH
    )
    critical_count = sum(
        1 for item in (*cal_issues, *cal_findings)
        if item.severity == RiskLevel.CRITICAL
    )

    return RiskCalibrationResult(
        status="success",
        calibrated_issues=cal_issues,
        calibrated_findings=cal_findings,
        high_risk_count=high_count,
        critical_risk_count=critical_count,
        summary=_build_calibration_summary(cal_issues, cal_findings),
    )
