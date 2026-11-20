import json
from copy import deepcopy
from pathlib import Path


import pytest

from matching.loader import (
    DataLoadError,
    load_all_data,
    load_mentoring_requests,
    load_profiles,
    load_project_requirements,
)
from matching.models import ConsultantProfile, MentoringRequest, ProjectRequirement
from test_data_files import (
    DATA_DIR,
    get_mentoring_requests,
    get_project_requirements,
    get_profiles,
)


def write_json(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False),
        encoding="utf-8",
    )


def test_real_data_is_loaded_and_validated():
    profiles = load_profiles(DATA_DIR / "profiles.json")
    projects = load_project_requirements(DATA_DIR / "project_requirements.json")
    requests = load_mentoring_requests(DATA_DIR / "mentoring_requests.json")

    assert len(profiles) == 50
    assert len(projects) == 8
    assert len(requests) == 8


def test_load_all_data_returns_all_validated_collections():
    profiles, projects, requests = load_all_data(DATA_DIR)

    assert len(profiles) == 50
    assert len(projects) == 8
    assert len(requests) == 8
    assert all(isinstance(profile, ConsultantProfile) for profile in profiles)
    assert all(isinstance(project, ProjectRequirement) for project in projects)
    assert all(isinstance(request, MentoringRequest) for request in requests)


def test_utf8_hungarian_fields_and_values_are_preserved():
    source_profile = get_profiles()[0]
    profile = load_profiles(DATA_DIR / "profiles.json")[0]

    assert profile.name == source_profile["név"]
    assert profile.languages[0].language == source_profile["nyelvtudás"][0]["nyelv"]
    assert any(ord(character) > 127 for character in profile.name)


def test_input_record_order_is_preserved(tmp_path):
    source_projects = get_project_requirements()
    ordered_projects = [deepcopy(source_projects[2]), deepcopy(source_projects[0])]
    path = tmp_path / "project_requirements.json"
    write_json(path, ordered_projects)

    projects = load_project_requirements(path)

    assert [project.id for project in projects] == [
        source_projects[2]["id"],
        source_projects[0]["id"],
    ]


def test_loader_does_not_modify_source_records(tmp_path):
    source_records = deepcopy(get_mentoring_requests()[:1])
    original_records = deepcopy(source_records)
    path = tmp_path / "mentoring_requests.json"
    write_json(path, source_records)

    load_mentoring_requests(path)

    assert source_records == original_records


def test_missing_file_raises_data_load_error(tmp_path):
    path = tmp_path / "missing.json"

    with pytest.raises(DataLoadError, match=r"file=.*missing\.json.*profiles"):
        load_profiles(path)


def test_invalid_json_raises_data_load_error(tmp_path):
    path = tmp_path / "profiles.json"
    path.write_text('{"profilok": [', encoding="utf-8")

    with pytest.raises(DataLoadError, match=r"file=.*profiles\.json.*invalid JSON"):
        load_profiles(path)


@pytest.mark.parametrize(
    ("loader", "filename", "source"),
    [
        (load_profiles, "profiles.json", []),
        (load_project_requirements, "project_requirements.json", {}),
        (load_mentoring_requests, "mentoring_requests.json", {}),
    ],
)
def test_wrong_top_level_structure_raises_data_load_error(
    loader, filename, source, tmp_path
):
    path = tmp_path / filename
    write_json(path, source)

    with pytest.raises(DataLoadError, match=r"unexpected top-level structure"):
        loader(path)


def test_missing_profilok_key_raises_data_load_error(tmp_path):
    path = tmp_path / "profiles.json"
    write_json(path, {"meta": {}})

    with pytest.raises(DataLoadError, match=r"missing required key: profilok"):
        load_profiles(path)


@pytest.mark.parametrize(
    "source",
    [
        {"profilok": []},
        {"profilok": [], "meta": []},
    ],
    ids=["missing-meta", "invalid-meta"],
)
def test_missing_or_invalid_meta_raises_data_load_error(source, tmp_path):
    path = tmp_path / "profiles.json"
    write_json(path, source)

    with pytest.raises(DataLoadError, match=r"unexpected top-level structure"):
        load_profiles(path)


def test_empty_profiles_dataset_is_accepted(tmp_path):
    path = tmp_path / "profiles.json"
    write_json(path, {"profilok": [], "meta": {}})

    assert load_profiles(path) == []


def test_empty_project_requirements_dataset_is_accepted(tmp_path):
    path = tmp_path / "project_requirements.json"
    write_json(path, [])

    assert load_project_requirements(path) == []


def test_empty_mentoring_requests_dataset_is_accepted(tmp_path):
    path = tmp_path / "mentoring_requests.json"
    write_json(path, [])

    assert load_mentoring_requests(path) == []


@pytest.mark.parametrize(
    ("loader", "filename", "source", "dataset"),
    [
        (load_profiles, "profiles.json", {"profilok": [None], "meta": {}}, "profiles"),
        (load_project_requirements, "project_requirements.json", [None], "project requirements"),
        (load_mentoring_requests, "mentoring_requests.json", [None], "mentoring requests"),
    ],
)
def test_non_dictionary_record_error_has_context(
    loader, filename, source, dataset, tmp_path
):
    path = tmp_path / filename
    write_json(path, source)

    with pytest.raises(DataLoadError) as error:
        loader(path)

    message = str(error.value)
    assert str(path) in message
    assert dataset in message
    assert "index=0" in message
    assert "record must be a dictionary" in message
    assert "None" in message


def test_pydantic_invalid_record_error_has_context(tmp_path):
    path = tmp_path / "project_requirements.json"
    write_json(path, [{"id": "PROJ-BAD"}])

    with pytest.raises(DataLoadError) as error:
        load_project_requirements(path)

    message = str(error.value)
    assert str(path) in message
    assert "project requirements" in message
    assert "index=0" in message
    assert "record_id='PROJ-BAD'" in message
    assert "Pydantic validation failed" in message
    assert "Field required" in message
