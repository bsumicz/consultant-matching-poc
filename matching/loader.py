from __future__ import annotations

import json
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from matching.models import ConsultantProfile, MentoringRequest, ProjectRequirement


class DataLoadError(RuntimeError):
    """Raised when a source data file cannot be loaded or validated."""


ModelT = TypeVar("ModelT", bound=BaseModel)


def _read_json(path: Path, dataset: str) -> Any:
    try:
        with path.open(encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError as exc:
        raise DataLoadError(
            f"file={path}; dataset={dataset}; file does not exist"
        ) from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise DataLoadError(
            f"file={path}; dataset={dataset}; invalid JSON: {exc}"
        ) from exc
    except OSError as exc:
        raise DataLoadError(
            f"file={path}; dataset={dataset}; could not read file: {exc}"
        ) from exc


def _validate_records(
    records: Any,
    *,
    path: Path,
    dataset: str,
    model_type: type[ModelT],
) -> list[ModelT]:
    if not isinstance(records, list):
        raise DataLoadError(
            f"file={path}; dataset={dataset}; unexpected top-level structure: "
            f"expected a list of records, got {type(records).__name__}"
        )

    validated: list[ModelT] = []
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            raise DataLoadError(
                f"file={path}; dataset={dataset}; index={index}; "
                f"record must be a dictionary, got {type(record).__name__}: {record!r}"
            )

        record_id = record.get("id")
        id_detail = f"; record_id={record_id!r}" if record_id is not None else ""
        try:
            validated.append(model_type.model_validate(record))
        except ValidationError as exc:
            raise DataLoadError(
                f"file={path}; dataset={dataset}; index={index}{id_detail}; "
                f"Pydantic validation failed: {exc}"
            ) from exc

    return validated


def load_profiles(path: Path | str) -> list[ConsultantProfile]:
    """Load and validate consultant profiles from a profiles JSON file."""
    source_path = Path(path)
    dataset = "profiles"
    source = _read_json(source_path, dataset)
    if not isinstance(source, dict):
        raise DataLoadError(
            f"file={source_path}; dataset={dataset}; unexpected top-level structure: "
            f"expected an object, got {type(source).__name__}"
        )
    if "profilok" not in source:
        raise DataLoadError(
            f"file={source_path}; dataset={dataset}; missing required key: profilok"
        )
    if "meta" not in source or not isinstance(source["meta"], dict):
        raise DataLoadError(
            f"file={source_path}; dataset={dataset}; unexpected top-level structure: "
            "expected a metadata object under meta"
        )

    return _validate_records(
        source["profilok"],
        path=source_path,
        dataset=dataset,
        model_type=ConsultantProfile,
    )


def load_project_requirements(path: Path | str) -> list[ProjectRequirement]:
    """Load and validate project requirements from a JSON file."""
    source_path = Path(path)
    dataset = "project requirements"
    source = _read_json(source_path, dataset)
    return _validate_records(
        source,
        path=source_path,
        dataset=dataset,
        model_type=ProjectRequirement,
    )


def load_mentoring_requests(path: Path | str) -> list[MentoringRequest]:
    """Load and validate mentoring requests from a JSON file."""
    source_path = Path(path)
    dataset = "mentoring requests"
    source = _read_json(source_path, dataset)
    return _validate_records(
        source,
        path=source_path,
        dataset=dataset,
        model_type=MentoringRequest,
    )


def load_all_data(
    data_directory: Path | str,
) -> tuple[list[ConsultantProfile], list[ProjectRequirement], list[MentoringRequest]]:
    """Load all three supported datasets from a data directory."""
    directory = Path(data_directory)
    return (
        load_profiles(directory / "profiles.json"),
        load_project_requirements(directory / "project_requirements.json"),
        load_mentoring_requests(directory / "mentoring_requests.json"),
    )
