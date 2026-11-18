import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"


def load_json(file_name: str) -> Any:
    path = DATA_DIR / file_name

    with path.open(encoding="utf-8") as file:
        return json.load(file)


def type_name(value: Any) -> str:
    if value is None:
        return "null"

    return type(value).__name__


def inspect_records(name: str, records: list[dict]) -> None:
    print(f"\n{'=' * 70}")
    print(name)
    print(f"Records: {len(records)}")
    print("=" * 70)

    all_keys = sorted(
        {
            key
            for record in records
            for key in record.keys()
        }
    )

    for key in all_keys:
        present_values = [
            record[key]
            for record in records
            if key in record
        ]

        missing_count = len(records) - len(present_values)
        type_counts = Counter(
            type_name(value)
            for value in present_values
        )

        print(f"\nField: {key}")
        print(f"  Present: {len(present_values)}")
        print(f"  Missing: {missing_count}")
        print(f"  Types: {dict(type_counts)}")


def main() -> None:
    profiles_data = load_json("profiles.json")
    project_requirements = load_json(
        "project_requirements.json"
    )
    mentoring_requests = load_json(
        "mentoring_requests.json"
    )

    inspect_records(
        "PROFILES",
        profiles_data["profilok"],
    )
    inspect_records(
        "PROJECT REQUIREMENTS",
        project_requirements,
    )
    inspect_records(
        "MENTORING REQUESTS",
        mentoring_requests,
    )


if __name__ == "__main__":
    report_path = PROJECT_ROOT / "schema_report.txt"

    with report_path.open(
        mode="w",
        encoding="utf-8",
        newline="\n",
    ) as report_file:
        original_stdout = sys.stdout

        try:
            sys.stdout = report_file
            main()
        finally:
            sys.stdout = original_stdout

    print(f"Schema report created: {report_path}")