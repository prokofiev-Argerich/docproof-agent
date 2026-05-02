import sys
from pathlib import Path
from collections import Counter

from app.services.document_parser import parse_docx
from app.services.paragraph_classifier import classify_paragraphs, decide_should_process


def main():
    if len(sys.argv) < 2:
        print("Usage: python -m app.utils.inspect_docx <path_to_docx>")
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
    type_counter = Counter(p.paragraph_type.value for p in paragraphs)
    process_count = sum(1 for p in paragraphs if p.should_process)
    skip_count = total - process_count

    print(f"Total paragraphs: {total}")
    print()
    print("Paragraph type distribution:")
    for ptype, count in sorted(type_counter.items(), key=lambda x: -x[1]):
        print(f"  {ptype}: {count}")
    print()
    print(f"should_process=true: {process_count}")
    print(f"skipped: {skip_count}")
    print()

    preview_count = min(20, total)
    print(f"First {preview_count} paragraphs:")
    print("-" * 100)
    for p in paragraphs[:preview_count]:
        text_preview = p.text[:60].replace("\n", " ")
        if len(p.text) > 60:
            text_preview += "..."
        print(
            f"  {p.uid} | {p.paragraph_type.value:<16} | "
            f"formula={p.has_formula!s:<5} | "
            f"process={p.should_process!s:<5} | "
            f"skip={p.skip_reason or '':<20} | "
            f"style={p.style_name or '':<20} | "
            f"{text_preview}"
        )
    print("-" * 100)


if __name__ == "__main__":
    main()
