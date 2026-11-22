"""Load project requirements and persist new local records without overwriting."""

from collections.abc import Mapping
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any
from uuid import uuid4

from pydantic import ValidationError

from matching.loader import load_project_requirements
from matching.models import ProjectRequirement
from matching.project_scoring import GRADE_RANK, LANGUAGE_LEVEL_RANK


class ProjectStoreError(RuntimeError):
    def __init__(self, message: str, path: Path | None = None) -> None:
        super().__init__(message)
        self.path = path


class ProjectInputError(ValueError):
    """A project requirement is missing data required by the scorer."""


def validate_project_input(requirement: ProjectRequirement) -> None:
    errors = []
    if not requirement.name.strip() or not requirement.description.strip():
        errors.append("Add meg a projektigény nevét és leírását.")
    for label, values in (
        ("kötelező kompetenciát", requirement.mandatory_skills),
        ("elfogadott pozíciót", requirement.seniority.positions),
        ("elvárt projektszerepet", requirement.expected_project_roles),
    ):
        if not values or any(not value.strip() for value in values):
            errors.append(f"Adj meg legalább egy {label}.")
    if requirement.seniority.minimum_grade.strip().upper() not in GRADE_RANK:
        errors.append("Válassz érvényes minimális szenioritási szintet.")
    if not requirement.language_requirements:
        errors.append("Adj hozzá legalább egy nyelvi követelményt.")
    for index, language in enumerate(requirement.language_requirements, start=1):
        if not language.language.strip() or language.minimum_level.strip().upper() not in LANGUAGE_LEVEL_RANK:
            errors.append(f"Add meg a(z) {index}. nyelvi követelmény nyelvét és minimumszintjét.")
    if errors:
        raise ProjectInputError(" ".join(errors))


def new_project_requirement(fields: Mapping[str, Any]) -> ProjectRequirement:
    requirement = ProjectRequirement.model_validate({**fields, "id": f"PROJ-LOCAL-{uuid4().hex}"})
    validate_project_input(requirement)
    return requirement


def load_effective_project_requirements(
    seed_path: Path | str, directory: Path | str
) -> list[ProjectRequirement]:
    requirements = load_project_requirements(seed_path)
    ids = {requirement.id for requirement in requirements}
    if len(ids) != len(requirements):
        raise ProjectStoreError("A projektigények forrásfájljában ismétlődő azonosító szerepel.")
    directory = Path(directory)
    try:
        files = sorted(directory.iterdir())
    except FileNotFoundError:
        return requirements
    except OSError:
        raise ProjectStoreError("A mentett projektigények mappája nem olvasható.") from None

    for path in files:
        if path.suffix != ".json":
            continue
        try:
            requirement = ProjectRequirement.model_validate_json(path.read_text(encoding="utf-8"))
            validate_project_input(requirement)
        except (OSError, UnicodeError, ValidationError, ProjectInputError):
            raise ProjectStoreError("Egy mentett projektigény hibás vagy nem olvasható.", path) from None
        if requirement.id in ids:
            raise ProjectStoreError("Ismétlődő projektigény-azonosító.", path)
        if path.stem != requirement.id:
            raise ProjectStoreError("Egy mentett projektigény azonosítója eltér a fájlnevétől.", path)
        ids.add(requirement.id)
        requirements.append(requirement)
    return requirements


def save_project_requirement(
    seed_path: Path | str, directory: Path | str, requirement: ProjectRequirement
) -> None:
    requirement = ProjectRequirement.model_validate_json(requirement.model_dump_json())
    validate_project_input(requirement)
    directory = Path(directory)
    existing = load_effective_project_requirements(seed_path, directory)
    if any(saved.id == requirement.id for saved in existing):
        raise ProjectStoreError("Ez a projektigény-azonosító már létezik.")
    suffix = requirement.id.removeprefix("PROJ-LOCAL-")
    if requirement.id == suffix or len(suffix) != 32 or any(c not in "0123456789abcdef" for c in suffix):
        raise ProjectStoreError("Érvénytelen helyi projektigény-azonosító.")

    target = directory / f"{requirement.id}.json"
    temporary_path = None
    try:
        directory.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=directory, suffix=".tmp", delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(requirement.model_dump_json(indent=2))
            temporary.flush()
            os.fsync(temporary.fileno())
        # Publish the complete file atomically and fail if another writer already used the ID.
        os.link(temporary_path, target)
    except FileExistsError:
        raise ProjectStoreError("Ez a projektigény-azonosító már létezik.") from None
    except OSError:
        raise ProjectStoreError("A projektigény mentése sikertelen.") from None
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
