import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"

PROFILES_FILE = DATA_DIR / "profiles.json"
PROJECT_REQUIREMENTS_FILE = DATA_DIR / "project_requirements.json"
MENTORING_REQUESTS_FILE = DATA_DIR / "mentoring_requests.json"


def load_json(path: Path):
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def test_data_files_exist():
    assert PROFILES_FILE.exists()
    assert PROJECT_REQUIREMENTS_FILE.exists()
    assert MENTORING_REQUESTS_FILE.exists()


def test_data_files_are_valid_json():
    load_json(PROFILES_FILE)
    load_json(PROJECT_REQUIREMENTS_FILE)
    load_json(MENTORING_REQUESTS_FILE)


def test_expected_record_counts():
    profiles_data = load_json(PROFILES_FILE)
    project_requirements = load_json(PROJECT_REQUIREMENTS_FILE)
    mentoring_requests = load_json(MENTORING_REQUESTS_FILE)

    assert len(profiles_data["profilok"]) == 50
    assert len(project_requirements) == 8
    assert len(mentoring_requests) == 8


def test_profile_metadata_matches_record_count():
    profiles_data = load_json(PROFILES_FILE)

    profiles = profiles_data["profilok"]
    declared_count = profiles_data["meta"]["profilok_száma"]

    assert declared_count == len(profiles)


import re


def get_profiles():
    return load_json(PROFILES_FILE)["profilok"]


def get_project_requirements():
    return load_json(PROJECT_REQUIREMENTS_FILE)


def get_mentoring_requests():
    return load_json(MENTORING_REQUESTS_FILE)


def assert_ids_are_present_and_unique(records):
    ids = [record.get("id") for record in records]

    assert all(ids), "At least one record has a missing or empty id."
    assert len(ids) == len(set(ids)), "Duplicate ids were found."


def assert_ids_match_pattern(records, pattern):
    invalid_ids = [
        record.get("id")
        for record in records
        if not re.fullmatch(pattern, record.get("id", ""))
    ]

    assert not invalid_ids, f"Invalid ids found: {invalid_ids}"


def test_profile_ids_are_present_and_unique():
    assert_ids_are_present_and_unique(get_profiles())


def test_project_requirement_ids_are_present_and_unique():
    assert_ids_are_present_and_unique(get_project_requirements())


def test_mentoring_request_ids_are_present_and_unique():
    assert_ids_are_present_and_unique(get_mentoring_requests())


def test_profile_ids_follow_expected_format():
    assert_ids_match_pattern(get_profiles(), r"P\d{3}")


def test_project_requirement_ids_follow_expected_format():
    assert_ids_match_pattern(
        get_project_requirements(),
        r"PROJ-\d{3}",
    )


def test_mentoring_request_ids_follow_expected_format():
    assert_ids_match_pattern(
        get_mentoring_requests(),
        r"MENTOR-\d{3}",
    )