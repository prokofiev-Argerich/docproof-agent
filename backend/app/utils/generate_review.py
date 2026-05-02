import sys
import uuid
from pathlib import Path

from app.schemas.task import ReviewConfig
from app.services.pipeline import run_review_pipeline


def main():
    if len(sys.argv) < 2:
        print("Usage: python -m app.utils.generate_review <path_to_docx>")
        sys.exit(1)

    file_path = sys.argv[1]
    path = Path(file_path)
    if not path.exists():
        print(f"Error: file not found: {file_path}")
        sys.exit(1)

    task_id = str(uuid.uuid4())
    original_filename = path.name
    config = ReviewConfig()

    print(f"Task ID: {task_id}")
    print(f"File: {path.resolve()}")
    print(f"Mode: {config.review_mode.value}")
    print()

    result = run_review_pipeline(
        task_id=task_id,
        file_path=str(path),
        original_filename=original_filename,
        config=config,
    )

    print(f"Output dir: {result.output_dir}")
    print()
    print("Stats:")
    for key, value in result.stats.items():
        if key == "output_files":
            print(f"  {key}:")
            for f in value:
                print(f"    - {f}")
        else:
            print(f"  {key}: {value}")
    print()
    print("Done.")


if __name__ == "__main__":
    main()
