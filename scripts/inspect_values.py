import json
from collections import Counter
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
REPORT_FILE = PROJECT_ROOT / "value_report.txt"


def load_json(file_name: str) -> Any:
    path = DATA_DIR / file_name

    with path.open(encoding="utf-8") as file:
        return json.load(file)


def add_counter(
    output: list[str],
    title: str,
    values: list[Any],
) -> None:
    output.append("")
    output.append(title)
    output.append("-" * len(title))

    counter = Counter(values)

    for value, count in sorted(
        counter.items(),
        key=lambda item: str(item[0]),
    ):
        output.append(f"{value!r}: {count}")


def add_weight_summary(
    output: list[str],
    title: str,
    records: list[dict],
) -> None:
    output.append("")
    output.append(title)
    output.append("-" * len(title))

    for record in records:
        weights = record["súlyok"]
        total = sum(weights.values())

        output.append(
            f"{record['id']}: "
            f"total={total:.6f}, "
            f"weights={weights}"
        )


def find_duplicates(values: list[str]) -> list[str]:
    counter = Counter(values)

    return sorted(
        value
        for value, count in counter.items()
        if count > 1
    )


def add_duplicate_summary(
    output: list[str],
    title: str,
    records: list[dict],
    field_name: str,
) -> None:
    output.append("")
    output.append(title)
    output.append("-" * len(title))

    found = False

    for record in records:
        duplicates = find_duplicates(
            record.get(field_name, [])
        )

        if duplicates:
            found = True
            output.append(
                f"{record['id']}: {duplicates}"
            )

    if not found:
        output.append("No duplicates found.")


def main() -> None:
    profiles_data = load_json("profiles.json")
    project_requirements = load_json(
        "project_requirements.json"
    )
    mentoring_requests = load_json(
        "mentoring_requests.json"
    )

    profiles = profiles_data["profilok"]
    output: list[str] = []

    add_counter(
        output,
        "PROFILE GRADES",
        [profile["grade"] for profile in profiles],
    )

    add_counter(
        output,
        "PROFILE POSITIONS",
        [profile["pozíció"] for profile in profiles],
    )

    add_counter(
        output,
        "PROFILE COMPETENCE CENTERS",
        [profile["cc"] for profile in profiles],
    )

    add_counter(
        output,
        "MENTOR AVAILABILITY",
        [
            profile["mentor_elérhető"]
            for profile in profiles
        ],
    )

    add_counter(
        output,
        "MENTORING FREQUENCY",
        [
            profile["mentorálás_gyakorisága"]
            for profile in profiles
        ],
    )

    add_counter(
        output,
        "SKILL LEVELS",
        [
            skill["szint"]
            for profile in profiles
            for skill in profile[
                "készségek_és_kompetenciák"
            ]
        ],
    )

    add_counter(
        output,
        "SKILL NAMES",
        [
            skill["megnevezés"]
            for profile in profiles
            for skill in profile[
                "készségek_és_kompetenciák"
            ]
        ],
    )

    add_counter(
        output,
        "LANGUAGES",
        [
            language["nyelv"]
            for profile in profiles
            for language in profile["nyelvtudás"]
        ],
    )

    add_counter(
        output,
        "LANGUAGE LEVELS",
        [
            language["szint"]
            for profile in profiles
            for language in profile["nyelvtudás"]
        ],
    )

    add_counter(
        output,
        "MENTORING REQUEST FREQUENCIES",
        [
            request["gyakoriság"]
            for request in mentoring_requests
        ],
    )

    add_counter(
        output,
        "MENTORING CONTACT FORMATS",
        [
            contact_format
            for request in mentoring_requests
            for contact_format in request[
                "kapcsolattartási_forma"
            ]
        ],
    )

    add_counter(
        output,
        "MENTORING DOMAIN PREFERENCES",
        [
            request["szakterületi_preferencia"]
            for request in mentoring_requests
        ],
    )

    add_weight_summary(
        output,
        "PROJECT WEIGHT SUMS",
        project_requirements,
    )

    add_weight_summary(
        output,
        "MENTORING WEIGHT SUMS",
        mentoring_requests,
    )

    add_duplicate_summary(
        output,
        "DUPLICATED REQUIRED PROJECT SKILLS",
        project_requirements,
        "kötelező_kompetenciák",
    )

    add_duplicate_summary(
        output,
        "DUPLICATED MENTORING TOPICS",
        mentoring_requests,
        "témák",
    )

    REPORT_FILE.write_text(
        "\n".join(output),
        encoding="utf-8",
    )

    print(f"Value report created: {REPORT_FILE}")


if __name__ == "__main__":
    main()