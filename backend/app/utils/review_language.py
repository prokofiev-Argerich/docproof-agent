import sys
from pathlib import Path
from collections import Counter

from app.services.document_parser import parse_docx
from app.services.paragraph_classifier import classify_paragraphs, decide_should_process
from app.services.language_review_engine import run_language_review


def main():
    if len(sys.argv) < 2:
        print("Usage: python -m app.utils.review_language <path_to_docx>")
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

    total = len(paragraphs)
    body_paras = [p for p in paragraphs if p.should_process]
    skipped = total - len(body_paras)

    print(f"Total paragraphs: {total}")
    print(f"Body paragraphs to review: {len(body_paras)}")
    print(f"Skipped paragraphs: {skipped}")
    print()

    results = run_language_review(paragraphs)

    need_rev = [r for r in results if r.need_revision]
    risk_counter = Counter(r.risk_level.value for r in results)

    print(f"Review results: {len(results)}")
    print(f"Need revision: {len(need_rev)}")
    print()
    print("Risk level distribution:")
    for level in ("low", "medium", "high", "critical"):
        count = risk_counter.get(level, 0)
        if count > 0:
            print(f"  {level}: {count}")
    print()

    preview_count = min(10, len(results))
    print(f"First {preview_count} results:")
    print("-" * 120)
    for r in results[:preview_count]:
        orig_preview = (r.original_text[:50] + "...") if len(r.original_text) > 50 else r.original_text
        rev_preview = ""
        if r.revised_text:
            rev_preview = (r.revised_text[:50] + "...") if len(r.revised_text) > 50 else r.revised_text

        issue_types = ", ".join(i.issue_type.value for i in r.language_issues) if r.language_issues else "-"

        print(f"  {r.paragraph_uid} | revision={r.need_revision!s:<5} | risk={r.risk_level.value:<8} | issues=[{issue_types}]")
        print(f"    original: {orig_preview}")
        if rev_preview:
            print(f"    revised:  {rev_preview}")
        print()
    print("-" * 120)


if __name__ == "__main__":
    main()
