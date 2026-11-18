import json
from collections import Counter
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
REPORT_FILE = PROJECT_ROOT / "nested_schema_report.txt"


def load_json(file_name: str) -> Any:
    path = DATA_DIR / file_name

    with path.open(encoding="utf-8") as file:
        return json.load(file)


def type_name(value: Any) -> str:
    if value is None:
        return "null"

    return type(value).__name__


def format_path(parts: list[str]) -> str:
    return ".".join(parts)


def inspect_values(
    values: list[Any],
    path: list[str],
    output: list[str],
    depth: int = 0,
    max_depth: int = 5,
) -> None:
    if depth > max_depth or not values:
        return

    present_values = [
        value
        for value in values
        if value is not None
    ]

    type_counts = Counter(
        type_name(value)
        for value in values
    )

    output.append("")
    output.append(f"Path: {format_path(path)}")
    output.append(f"  Values inspected: {len(values)}")
    output.append(f"  Null values: {len(values) - len(present_values)}")
    output.append(f"  Types: {dict(type_counts)}")

    dictionary_values = [
        value
        for value in present_values
        if isinstance(value, dict)
    ]

    if dictionary_values:
        inspect_dictionaries(
            dictionary_values,
            path,
            output,
            depth + 1,
            max_depth,
        )

    list_values = [
        value
        for value in present_values
        if isinstance(value, list)
    ]

    if list_values:
        inspect_lists(
            list_values,
            path,
            output,
            depth + 1,
            max_depth,
        )


def inspect_dictionaries(
    dictionaries: list[dict],
    path: list[str],
    output: list[str],
    depth: int,
    max_depth: int,
) -> None:
    all_keys = sorted(
        {
            key
            for dictionary in dictionaries
            for key in dictionary.keys()
        }
    )

    output.append(f"  Dictionary records: {len(dictionaries)}")
    output.append(f"  Dictionary keys: {all_keys}")

    for key in all_keys:
        key_values = [
            dictionary[key]
            for dictionary in dictionaries
            if key in dictionary
        ]

        missing_count = len(dictionaries) - len(key_values)

        output.append("")
        output.append(
            f"  Field: {format_path(path + [key])}"
        )
        output.append(f"    Present: {len(key_values)}")
        output.append(f"    Missing: {missing_count}")
        output.append(
            "    Types: "
            f"{dict(Counter(type_name(value) for value in key_values))}"
        )

        inspect_values(
            key_values,
            path + [key],
            output,
            depth,
            max_depth,
        )


def inspect_lists(
    lists: list[list],
    path: list[str],
    output: list[str],
    depth: int,
    max_depth: int,
) -> None:
    lengths = [len(value) for value in lists]
    items = [
        item
        for value in lists
        for item in value
    ]

    output.append(f"  List records: {len(lists)}")
    output.append(f"  Empty lists: {sum(length == 0 for length in lengths)}")
    output.append(f"  Minimum length: {min(lengths, default=0)}")
    output.append(f"  Maximum length: {max(lengths, default=0)}")
    output.append(f"  Total items: {len(items)}")
    output.append(
        "  Item types: "
        f"{dict(Counter(type_name(item) for item in items))}"
    )

    if not items:
        return

    dictionary_items = [
        item
        for item in items
        if isinstance(item, dict)
    ]

    if dictionary_items:
        inspect_dictionaries(
            dictionary_items,
            path + ["[]"],
            output,
            depth,
            max_depth,
        )

    nested_lists = [
        item
        for item in items
        if isinstance(item, list)
    ]

    if nested_lists:
        inspect_lists(
            nested_lists,
            path + ["[]"],
            output,
            depth,
            max_depth,
        )


def inspect_dataset(
    name: str,
    records: list[dict],
    output: list[str],
) -> None:
    output.append("=" * 80)
    output.append(name)
    output.append(f"Records: {len(records)}")
    output.append("=" * 80)

    inspect_dictionaries(
        records,
        [name.lower().replace(" ", "_")],
        output,
        depth=0,
        max_depth=5,
    )

    output.append("")
    output.append("")


def main() -> None:
    profiles_data = load_json("profiles.json")
    project_requirements = load_json(
        "project_requirements.json"
    )
    mentoring_requests = load_json(
        "mentoring_requests.json"
    )

    output: list[str] = []

    inspect_dataset(
        "PROFILES",
        profiles_data["profilok"],
        output,
    )

    inspect_dataset(
        "PROJECT REQUIREMENTS",
        project_requirements,
        output,
    )

    inspect_dataset(
        "MENTORING REQUESTS",
        mentoring_requests,
        output,
    )

    REPORT_FILE.write_text(
        "\n".join(output),
        encoding="utf-8",
    )

    print(f"Nested schema report created: {REPORT_FILE}")


if __name__ == "__main__":
    main()