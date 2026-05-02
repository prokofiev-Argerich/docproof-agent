import sys
from pathlib import Path
from collections import Counter

from app.services.document_parser import parse_docx
from app.services.paragraph_classifier import classify_paragraphs, decide_should_process
from app.services.format_rule_engine import run_format_checks


def main():
    if len(sys.argv) < 2:
        print("Usage: python -m app.utils.check_format <path_to_docx>")
        sys.exit(1)

    file_path = sys.argv[1]
    path = Path(file_path)
    if not path.exists():
        print(f"Error: file not found: {file_path}")
        sys.exit(1)

    print(f"Parsing: {path.resolve()}")
    print()

    paragraphs = parse_docx(str(path))
    paragraphs = classify_paragraphs(paragraphs)
    paragraphs = decide_should_process(paragraphs)
    issues = run_format_checks(paragraphs)

    total = len(paragraphs)
    total_issues = len(issues)
    severity_counter = Counter(i.severity.value for i in issues)

    print(f"Total paragraphs: {total}")
    print(f"Format issues: {total_issues}")
    print()
    print("Issues by severity:")
    for sev, count in sorted(severity_counter.items()):
        print(f"  {sev}: {count}")
    print()

    preview_count = min(20, total_issues)
    print(f"First {preview_count} issues:")
    print("-" * 100)
    for issue in issues[:preview_count]:
        print(
            f"  {issue.paragraph_uid or 'global':<10} | "
            f"{issue.issue_name:<30} | "
            f"actual={issue.actual_value or '':<20} | "
            f"expected={issue.expected_value or '':<20} | "
            f"{issue.severity.value:<8} | "
            f"{issue.suggestion}"
        )
    print("-" * 100)


if __name__ == "__main__":
    main()
