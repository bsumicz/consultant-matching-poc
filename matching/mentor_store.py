"""Persist local mentoring requests in a directory scoped to the mentee."""

import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID

from pydantic import ValidationError

from matching.models import MentoringRequest


class MentorStoreError(RuntimeError):
    """A local mentoring request could not be read or written."""


def _owner_directory(directory: Path, owner_id: str) -> Path:
    return directory / hashlib.sha256(owner_id.encode("utf-8")).hexdigest()


def _valid_id(request_id: str) -> bool:
    try:
        return UUID(hex=request_id).hex == request_id
    except ValueError:
        return False


def load_mentor_requirements(directory: Path, owner_id: str) -> list[MentoringRequest]:
    try:
        files = sorted(_owner_directory(directory, owner_id).iterdir())
    except FileNotFoundError:
        return []
    except OSError:
        raise MentorStoreError("A mentett mentorálási igények mappája nem olvasható.") from None

    requirements = []
    for path in files:
        if path.suffix != ".json":
            continue
        try:
            request = MentoringRequest.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValidationError):
            raise MentorStoreError("Egy mentett mentorálási igény hibás vagy nem olvasható.") from None
        if path.stem != request.id or not _valid_id(request.id):
            raise MentorStoreError("Egy mentett mentorálási igény azonosítója érvénytelen.")
        requirements.append(request)
    return sorted(requirements, key=lambda request: (request.name.casefold(), request.id))


def save_mentor_requirement(
    directory: Path, owner_id: str, request: MentoringRequest, *, editing: bool
) -> None:
    if not _valid_id(request.id):
        raise MentorStoreError("A mentorálási igény azonosítója érvénytelen.")
    directory = _owner_directory(directory, owner_id)
    target = directory / f"{request.id}.json"
    temporary_path = None
    try:
        if editing and not target.is_file():
            raise MentorStoreError("A szerkesztett mentorálási igény már nem található.")
        directory.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=directory, suffix=".tmp", delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(request.model_dump_json(indent=2))
            temporary.flush()
            os.fsync(temporary.fileno())
        if editing:
            os.replace(temporary_path, target)
        else:
            os.link(temporary_path, target)
    except OSError:
        raise MentorStoreError("A mentorálási igény mentése sikertelen.") from None
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
