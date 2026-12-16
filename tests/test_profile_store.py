from pathlib import Path

import pytest
from pydantic import ValidationError

from matching.loader import load_mentoring_requests, load_profiles, load_project_requirements
from matching.mentor_scoring import rank_mentor_matches
from matching.profile_store import (
    ProfileConflictError,
    ProfileStoreError,
    load_effective_profiles,
    save_profile,
)
from matching.project_scoring import rank_project_matches


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
SEED_PATH = DATA_DIR / "profiles.json"


def test_reloads_nested_edits_from_disk_and_preserves_other_profiles(tmp_path):
    original_bytes = SEED_PATH.read_bytes()
    original = load_profiles(SEED_PATH)
    baseline = original[0]
    updated = save_profile(
        SEED_PATH,
        tmp_path,
        baseline,
        {
            "skills": [
                {"name": baseline.skills[0].name, "level": 5},
                {"name": "Demókompetencia", "level": 3},
            ],
            "tools": [*baseline.tools, "Demóeszköz"],
            "employment": [{"employer": "Demó", "position": "Elemző", "start_year": 2024, "end_year": "jelenleg"}],
        },
    )

    effective = load_effective_profiles(SEED_PATH, tmp_path)
    assert effective == [updated, *original[1:]]
    assert updated.id == baseline.id
    assert [skill.level for skill in updated.skills] == [5, 3]
    assert updated.tools[-1] == "Demóeszköz"
    assert updated.employment[0].end_year == "jelenleg"
    assert SEED_PATH.read_bytes() == original_bytes


def test_invalid_profile_and_id_change_are_rejected(tmp_path):
    baseline = load_profiles(SEED_PATH)[0]
    with pytest.raises(ValidationError):
        save_profile(SEED_PATH, tmp_path, baseline, {"skills": [{"name": "Demó", "level": 6}]})
    with pytest.raises(ValidationError):
        save_profile(SEED_PATH, tmp_path, baseline, {"mentor_available": "igen", "mentoring_frequency": None})
    with pytest.raises(ProfileStoreError, match="ID"):
        save_profile(SEED_PATH, tmp_path, baseline, {"id": "P002"})
    assert not list(tmp_path.iterdir())


def test_stale_save_does_not_replace_newer_edits(tmp_path):
    baseline = load_profiles(SEED_PATH)[0]
    updated = save_profile(SEED_PATH, tmp_path, baseline, {"position": "Demópozíció"})
    with pytest.raises(ProfileConflictError):
        save_profile(SEED_PATH, tmp_path, baseline, {"position": "Régi változat"})
    assert load_effective_profiles(SEED_PATH, tmp_path)[0] == updated


def test_corrupt_file_is_reported_and_preserved(tmp_path):
    baseline = load_profiles(SEED_PATH)[0]
    save_profile(SEED_PATH, tmp_path, baseline, {})
    [stored] = tmp_path.glob("*.json")
    stored.write_text("{", encoding="utf-8")
    with pytest.raises(ProfileStoreError):
        load_effective_profiles(SEED_PATH, tmp_path)
    with pytest.raises(ProfileStoreError):
        save_profile(SEED_PATH, tmp_path, baseline, {})
    assert stored.read_text(encoding="utf-8") == "{"


def test_failed_replace_preserves_last_save(tmp_path, monkeypatch):
    baseline = load_profiles(SEED_PATH)[0]
    updated = save_profile(SEED_PATH, tmp_path, baseline, {"position": "Demópozíció"})

    def fail_replace(*args):
        raise OSError("replace failed")

    monkeypatch.setattr(Path, "replace", fail_replace)
    with pytest.raises(ProfileStoreError):
        save_profile(SEED_PATH, tmp_path, updated, {"position": "Új változat"})
    assert load_effective_profiles(SEED_PATH, tmp_path)[0] == updated
    assert not list(tmp_path.glob("*.tmp"))


def test_both_matching_engines_can_use_latest_profiles(tmp_path):
    baseline = next(profile for profile in load_profiles(SEED_PATH) if profile.mentor_available)
    project = load_project_requirements(DATA_DIR / "project_requirements.json")[0]
    mentoring = load_mentoring_requests(DATA_DIR / "mentoring_requests.json")[0]
    updated = save_profile(SEED_PATH, tmp_path, baseline, {"name": "Demó Álprofil"})
    effective = load_effective_profiles(SEED_PATH, tmp_path)

    for results in (rank_project_matches(effective, project), rank_mentor_matches(effective, mentoring)):
        result = next(result for result in results if result.profile_id == baseline.id)
        assert result.profile_name == updated.name
