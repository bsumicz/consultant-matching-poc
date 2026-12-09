from pathlib import Path

import pytest
from pydantic import ValidationError

from matching.loader import load_project_requirements
from matching.project_store import (
    ProjectInputError,
    ProjectStoreError,
    load_effective_project_requirements,
    new_project_requirement,
    save_project_requirement,
)


SEED = Path(__file__).resolve().parents[1] / "data" / "project_requirements.json"


@pytest.fixture
def project_fields():
    return load_project_requirements(SEED)[0].model_dump(exclude={"id"})


def test_load_seed_and_reload_saved_project(tmp_path, project_fields):
    original = SEED.read_bytes()
    seeds = load_project_requirements(SEED)
    local = tmp_path / "projects"
    assert load_effective_project_requirements(SEED, local) == seeds
    project = new_project_requirement({**project_fields, "name": "Belső demóprojekt"})
    save_project_requirement(SEED, local, project)
    assert load_effective_project_requirements(SEED, local) == [*seeds, project]
    assert SEED.read_bytes() == original


def test_validates_required_fields_and_weights(project_fields):
    with pytest.raises(ProjectInputError, match="kompetenciát"):
        new_project_requirement({**project_fields, "mandatory_skills": []})
    with pytest.raises(ValidationError):
        new_project_requirement({
            **project_fields, "weights": {**project_fields["weights"], "mandatory_skills": 0.9}
        })


def test_duplicate_ids_preserve_existing_file(tmp_path, project_fields):
    project = new_project_requirement(project_fields)
    save_project_requirement(SEED, tmp_path, project)
    conflicting = project.model_copy(update={"name": "Másik projekt"})
    with pytest.raises(ProjectStoreError, match="már létezik"):
        save_project_requirement(SEED, tmp_path, conflicting)
    assert load_effective_project_requirements(SEED, tmp_path)[-1] == project

    seed_project = load_project_requirements(SEED)[0]
    duplicate = tmp_path / "duplicate.json"
    duplicate.write_text(seed_project.model_dump_json(), encoding="utf-8")
    with pytest.raises(ProjectStoreError, match="Ismétlődő") as caught:
        load_effective_project_requirements(SEED, tmp_path)
    assert caught.value.path == duplicate


def test_corrupt_local_project_is_reported_and_preserved(tmp_path, project_fields):
    corrupt = tmp_path / "corrupt.json"
    corrupt.write_text("{", encoding="utf-8")
    with pytest.raises(ProjectStoreError) as caught:
        load_effective_project_requirements(SEED, tmp_path)
    assert caught.value.path == corrupt
    with pytest.raises(ProjectStoreError):
        save_project_requirement(SEED, tmp_path, new_project_requirement(project_fields))
    assert corrupt.read_text(encoding="utf-8") == "{"
