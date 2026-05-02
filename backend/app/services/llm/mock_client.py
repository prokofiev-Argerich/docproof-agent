from app.core.enums import LanguageIssueType, RiskLevel
from app.schemas.review import (
    LanguageIssue,
    LanguageReviewInput,
    LanguageReviewResult,
    StyleScore,
)
from app.services.llm.base import LLMClient


KEYWORD_RULES = [
    {
        "keyword": "这个东西",
        "issue_type": LanguageIssueType.COLLOQUIAL_EXPRESSION,
        "original_phrase": "这个东西",
        "suggested_phrase": "该方法",
        "reason": "原表达口语化且指代不明。",
        "severity": RiskLevel.MEDIUM,
        "suggestion": "建议避免口语化表达。",
    },
    {
        "keyword": "搞清楚",
        "issue_type": LanguageIssueType.COLLOQUIAL_EXPRESSION,
        "original_phrase": "搞清楚",
        "suggested_phrase": "明确",
        "reason": "原表达口语化，不符合学术写作规范。",
        "severity": RiskLevel.MEDIUM,
        "suggestion": "建议使用更正式的表达。",
    },
    {
        "keyword": "非常好",
        "issue_type": LanguageIssueType.NON_ACADEMIC_TONE,
        "original_phrase": "非常好",
        "suggested_phrase": "具有较高的有效性",
        "reason": "原表达主观且不够学术。",
        "severity": RiskLevel.MEDIUM,
        "suggestion": "建议使用客观、学术化的表达。",
    },
    {
        "keyword": "完全解决",
        "issue_type": LanguageIssueType.OVERSTATEMENT,
        "original_phrase": "完全解决",
        "suggested_phrase": "在一定程度上缓解",
        "reason": "原表达过于绝对，缺少证据支撑。",
        "severity": RiskLevel.HIGH,
        "suggestion": "建议弱化绝对化结论。",
    },
    {
        "keyword": "显著提升",
        "issue_type": LanguageIssueType.OVERSTATEMENT,
        "original_phrase": "显著提升",
        "suggested_phrase": "有所提升",
        "reason": "未提供统计显著性证据，不宜使用'显著'。",
        "severity": RiskLevel.HIGH,
        "suggestion": "建议在无统计证据时避免使用'显著'。",
    },
    {
        "keyword": "很多很多",
        "issue_type": LanguageIssueType.WORDINESS,
        "original_phrase": "很多很多",
        "suggested_phrase": "大量",
        "reason": "原表达冗余重复，不符合学术简洁性要求。",
        "severity": RiskLevel.MEDIUM,
        "suggestion": "建议精简冗余表达。",
    },
]

RISK_PRIORITY = {
    RiskLevel.LOW: 0,
    RiskLevel.MEDIUM: 1,
    RiskLevel.HIGH: 2,
    RiskLevel.CRITICAL: 3,
}


class MockLLMClient(LLMClient):
    def review_language(self, input_data: LanguageReviewInput) -> LanguageReviewResult:
        text = input_data.current_text
        matched_rules = [r for r in KEYWORD_RULES if r["keyword"] in text]

        if not matched_rules:
            return LanguageReviewResult(
                paragraph_uid=input_data.paragraph_uid,
                status="success",
                need_revision=False,
                original_text=text,
                revised_text=None,
                risk_level=RiskLevel.LOW,
            )

        issues = []
        suggestions = []
        reasons = []
        revised = text

        for rule in matched_rules:
            issues.append(LanguageIssue(
                issue_type=rule["issue_type"],
                original_phrase=rule["original_phrase"],
                suggested_phrase=rule["suggested_phrase"],
                reason=rule["reason"],
                severity=rule["severity"],
            ))
            suggestions.append(rule["suggestion"])
            reasons.append(rule["reason"])
            revised = revised.replace(rule["original_phrase"], rule["suggested_phrase"])

        max_severity = max(
            (r["severity"] for r in matched_rules),
            key=lambda s: RISK_PRIORITY.get(s, 0),
        )

        has_high = any(
            RISK_PRIORITY.get(r["severity"], 0) >= RISK_PRIORITY[RiskLevel.HIGH]
            for r in matched_rules
        )

        style_score = StyleScore(
            academic_tone=2 if has_high else 3,
            conciseness=3,
            clarity=3,
            logical_coherence=3,
        )

        return LanguageReviewResult(
            paragraph_uid=input_data.paragraph_uid,
            status="success",
            need_revision=True,
            original_text=text,
            revised_text=revised,
            language_issues=issues,
            suggestions=suggestions,
            reasons=reasons,
            style_score=style_score,
            risk_level=max_severity,
        )
