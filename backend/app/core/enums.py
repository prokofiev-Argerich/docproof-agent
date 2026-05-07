from enum import Enum


class ParagraphType(str, Enum):
    BODY = "body"
    HEADING = "heading"
    FORMULA = "formula"
    FIGURE_CAPTION = "figure_caption"
    TABLE_CAPTION = "table_caption"
    REFERENCE = "reference"
    CODE = "code"
    FOOTNOTE = "footnote"
    EMPTY = "empty"
    UNKNOWN = "unknown"


class ReviewMode(str, Enum):
    FORMAT_ONLY = "format_only"
    LANGUAGE_ONLY = "language_only"
    COMBINED = "combined"
    STRICT_REVIEWER = "strict_reviewer"


class ReviewStrength(str, Enum):
    MILD = "mild"
    STANDARD = "standard"
    STRICT = "strict"


class FormulaMode(str, Enum):
    SKIP = "skip"
    TEXT_ONLY = "text_only"


class TaskStatus(str, Enum):
    CREATED = "created"
    QUEUED = "queued"
    PARSING = "parsing"
    CLASSIFYING = "classifying"
    CHECKING_FORMAT = "checking_format"
    REVIEWING_LANGUAGE = "reviewing_language"
    GENERATING_OUTPUTS = "generating_outputs"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    PARTIAL_COMPLETED = "partial_completed"
    PAUSED = "paused"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
    SKIP = "skip"


class LanguageIssueType(str, Enum):
    COLLOQUIAL_EXPRESSION = "colloquial_expression"
    NON_ACADEMIC_TONE = "non_academic_tone"
    WORDINESS = "wordiness"
    AMBIGUOUS_REFERENCE = "ambiguous_reference"
    OVERSTATEMENT = "overstatement"
    WEAK_LOGIC_CONNECTION = "weak_logic_connection"
    TERM_INCONSISTENCY = "term_inconsistency"
    CITATION_EXPRESSION_ISSUE = "citation_expression_issue"
    FIGURE_TABLE_REFERENCE_ISSUE = "figure_table_reference_issue"
    FORMULA_REFERENCE_ISSUE = "formula_reference_issue"
    PUNCTUATION_ISSUE = "punctuation_issue"
    UNIT_FORMAT_ISSUE = "unit_format_issue"
