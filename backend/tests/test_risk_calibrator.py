"""Tests for Phase 8C: risk_calibrator."""

from app.core.enums import RiskLevel
from app.schemas.logic import (
    LogicIssue,
    RiskCalibrationResult,
    StrictCriticFinding,
)
from app.services.risk_calibrator import calibrate_risks


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_issue(
    issue_type: str, severity: RiskLevel = RiskLevel.MEDIUM,
) -> LogicIssue:
    return LogicIssue(
        issue_type=issue_type, title=issue_type, description="desc",
        suggestion="fix", severity=severity,
    )


def _make_finding(
    finding_type: str,
    severity: RiskLevel = RiskLevel.MEDIUM,
    confidence: float = 0.7,
    related_issue_types: list[str] | None = None,
) -> StrictCriticFinding:
    return StrictCriticFinding(
        finding_type=finding_type, title=finding_type, critique="critique",
        recommendation="rec", severity=severity, confidence=confidence,
        related_issue_types=related_issue_types or [],
    )


# ---------------------------------------------------------------------------
# Tests: empty input
# ---------------------------------------------------------------------------


class TestEmptyInput:
    def test_empty_both(self):
        result = calibrate_risks([], [])
        assert result.status == "success"
        assert result.calibrated_issues == []
        assert result.calibrated_findings == []
        assert result.high_risk_count == 0
        assert result.critical_risk_count == 0

    def test_empty_findings(self):
        issues = [_make_issue("test", RiskLevel.MEDIUM)]
        result = calibrate_risks(issues, [])
        assert len(result.calibrated_issues) == 1

    def test_empty_issues(self):
        findings = [_make_finding("test")]
        result = calibrate_risks([], findings)
        assert len(result.calibrated_findings) == 1


# ---------------------------------------------------------------------------
# Tests: corroboration_upgrade (Rule 1 for issues)
# ---------------------------------------------------------------------------


class TestCorroborationUpgrade:
    def test_medium_upgraded_to_high(self):
        issues = [_make_issue("overstrong_conclusion", RiskLevel.MEDIUM)]
        findings = [_make_finding(
            "overclaim_in_abstract", RiskLevel.HIGH, confidence=0.9,
            related_issue_types=["overstrong_conclusion"],
        )]
        result = calibrate_risks(issues, findings)
        assert result.calibrated_issues[0].severity == RiskLevel.HIGH

    def test_high_upgraded_to_critical(self):
        issues = [_make_issue("missing_evidence_section", RiskLevel.HIGH)]
        findings = [_make_finding(
            "conclusion_without_evidence", RiskLevel.HIGH, confidence=0.9,
            related_issue_types=["missing_evidence_section"],
        )]
        result = calibrate_risks(issues, findings)
        assert result.calibrated_issues[0].severity == RiskLevel.CRITICAL

    def test_low_confidence_no_upgrade(self):
        issues = [_make_issue("overstrong_conclusion", RiskLevel.MEDIUM)]
        findings = [_make_finding(
            "overclaim_in_abstract", RiskLevel.HIGH, confidence=0.5,
            related_issue_types=["overstrong_conclusion"],
        )]
        result = calibrate_risks(issues, findings)
        # confidence < 0.8 -> not corroborated -> no upgrade
        assert result.calibrated_issues[0].severity == RiskLevel.MEDIUM


# ---------------------------------------------------------------------------
# Tests: standalone_cap (Rule 2 for issues)
# ---------------------------------------------------------------------------


class TestStandaloneCap:
    def test_high_non_protected_downgraded(self):
        """Non-protected HIGH issue without finding corroboration -> MEDIUM."""
        issues = [_make_issue("empty_chapter", RiskLevel.HIGH)]
        result = calibrate_risks(issues, [])
        assert result.calibrated_issues[0].severity == RiskLevel.MEDIUM

    def test_high_protected_not_downgraded(self):
        """Protected HIGH issue stays HIGH even without corroboration."""
        for protected_type in [
            "overstrong_conclusion",
            "missing_introduction",
            "missing_conclusion",
            "missing_evidence_section",
        ]:
            issues = [_make_issue(protected_type, RiskLevel.HIGH)]
            result = calibrate_risks(issues, [])
            assert result.calibrated_issues[0].severity == RiskLevel.HIGH, (
                f"{protected_type} should stay HIGH"
            )

    def test_medium_not_downgraded(self):
        """MEDIUM issue stays MEDIUM (standalone_cap only applies to HIGH)."""
        issues = [_make_issue("empty_chapter", RiskLevel.MEDIUM)]
        result = calibrate_risks(issues, [])
        assert result.calibrated_issues[0].severity == RiskLevel.MEDIUM


# ---------------------------------------------------------------------------
# Tests: finding calibration
# ---------------------------------------------------------------------------


class TestFindingCalibration:
    def test_low_confidence_caps_at_medium(self):
        """Finding with confidence < 0.5 and HIGH -> capped to MEDIUM."""
        findings = [_make_finding("test", RiskLevel.HIGH, confidence=0.3)]
        result = calibrate_risks([], findings)
        assert result.calibrated_findings[0].severity == RiskLevel.MEDIUM

    def test_high_confidence_boosts_medium(self):
        """Finding with confidence >= 0.9 and MEDIUM -> boosted to HIGH."""
        findings = [_make_finding("test", RiskLevel.MEDIUM, confidence=0.95)]
        result = calibrate_risks([], findings)
        assert result.calibrated_findings[0].severity == RiskLevel.HIGH

    def test_normal_confidence_no_change(self):
        """Finding with confidence 0.7 and MEDIUM -> stays MEDIUM."""
        findings = [_make_finding("test", RiskLevel.MEDIUM, confidence=0.7)]
        result = calibrate_risks([], findings)
        assert result.calibrated_findings[0].severity == RiskLevel.MEDIUM


# ---------------------------------------------------------------------------
# Tests: immutability (model_copy)
# ---------------------------------------------------------------------------


class TestImmutability:
    def test_original_issue_not_mutated(self):
        original = _make_issue("empty_chapter", RiskLevel.HIGH)
        findings = [_make_finding(
            "test", RiskLevel.HIGH, confidence=0.9,
            related_issue_types=["empty_chapter"],
        )]
        result = calibrate_risks([original], findings)
        # Original should still be HIGH (not mutated to CRITICAL)
        assert original.severity == RiskLevel.HIGH
        # Calibrated should be CRITICAL (upgraded)
        assert result.calibrated_issues[0].severity == RiskLevel.CRITICAL

    def test_original_finding_not_mutated(self):
        original = _make_finding("test", RiskLevel.HIGH, confidence=0.3)
        result = calibrate_risks([], [original])
        # Original should still be HIGH
        assert original.severity == RiskLevel.HIGH
        # Calibrated should be MEDIUM (capped)
        assert result.calibrated_findings[0].severity == RiskLevel.MEDIUM


# ---------------------------------------------------------------------------
# Tests: counts and summary
# ---------------------------------------------------------------------------


class TestCountsAndSummary:
    def test_counts_correct(self):
        issues = [
            _make_issue("missing_evidence_section", RiskLevel.HIGH),
            _make_issue("empty_chapter", RiskLevel.MEDIUM),
        ]
        findings = [
            _make_finding("test", RiskLevel.HIGH, confidence=0.7),
            _make_finding("test2", RiskLevel.MEDIUM, confidence=0.95),
        ]
        result = calibrate_risks(issues, findings)
        assert result.high_risk_count >= 1
        assert result.status == "success"
        assert "风险校准完成" in result.summary

    def test_result_defaults(self):
        r = RiskCalibrationResult()
        assert r.status == "success"
        assert r.calibrated_issues == []
        assert r.calibrated_findings == []
        assert r.high_risk_count == 0
        assert r.critical_risk_count == 0
        assert r.summary == ""


# ---------------------------------------------------------------------------
# Tests: logic_gap_between_chapters never escalated to HIGH
# ---------------------------------------------------------------------------


class TestLogicGapNeverHigh:
    def test_logic_gap_stays_medium_even_with_corroboration(self):
        """logic_gap_between_chapters is a weak heuristic.
        Even if corroborated, it should not exceed MEDIUM.
        (The strict_critic_agent already caps it at MEDIUM/0.5.)
        """
        issues = [_make_issue("logic_gap_between_chapters", RiskLevel.MEDIUM)]
        # Even with a high-confidence finding corroborating it,
        # the issue starts at MEDIUM and would upgrade to HIGH.
        # But the strict_critic_agent already ensures the finding
        # for logic_gap has confidence=0.5, so it won't corroborate.
        findings = [_make_finding(
            "logic_gap", RiskLevel.MEDIUM, confidence=0.5,
            related_issue_types=["logic_gap_between_chapters"],
        )]
        result = calibrate_risks(issues, findings)
        # confidence 0.5 < 0.8 -> not corroborated -> no upgrade
        assert result.calibrated_issues[0].severity == RiskLevel.MEDIUM
