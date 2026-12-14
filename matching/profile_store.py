"""Persist local demo profile overrides independently of the seed dataset."""

import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from typing import Any

from pydantic import ValidationError

from matching.loader import load_profiles
from matching.mentor_scoring import FREQUENCY_RANK
from matching.models import ConsultantProfile
from matching.project_scoring import GRADE_RANK, LANGUAGE_LEVEL_RANK


class ProfileStoreError(RuntimeError):
    """A saved profile could not be read or written safely."""

    def __init__(self, message: str, path: Path | None = None) -> None:
        super().__init__(message)
        self.path = path


class ProfileConflictError(ProfileStoreError):
    """The profile was changed by another session while editing."""


class ProfileCompatibilityError(ValueError):
    """A profile value cannot be used by the matching engines."""


_write_lock = Lock()


def _profile_path(directory: Path, profile_id: str) -> Path:
    filename = hashlib.sha256(profile_id.encode("utf-8")).hexdigest()
    return directory / f"{filename}.json"


def profile_payload(profile: ConsultantProfile) -> dict[str, Any]:
    """Return input compatible with the model's localized availability validator."""
    data = profile.model_dump(mode="json")
    data["mentor_available"] = "igen" if profile.mentor_available else "nem"
    return data


def _load_override(directory: Path, seed: ConsultantProfile) -> ConsultantProfile:
    path = _profile_path(directory, seed.id)
    try:
        content = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return seed
    except (OSError, UnicodeError):
        raise ProfileStoreError("Saved profile file is unreadable.", path) from None

    try:
        profile = ConsultantProfile.model_validate_json(content)
        _validate_matching_values(profile)
    except (ValidationError, ProfileCompatibilityError):
        raise ProfileStoreError("Saved profile file is invalid.", path) from None
    if profile.id != seed.id:
        raise ProfileStoreError("Saved profile ID does not match the seed profile.", path)
    return profile


def load_effective_profiles(
    seed_path: Path | str, directory: Path | str
) -> list[ConsultantProfile]:
    """Return validated profiles in seed order, applying local overrides by ID."""
    storage = Path(directory)
    return [_load_override(storage, profile) for profile in load_profiles(seed_path)]


def load_effective_profile(
    seed_path: Path | str, directory: Path | str, profile_id: str,
) -> ConsultantProfile | None:
    """Apply the current saved override for one profile, if it still exists."""
    for seed in load_profiles(seed_path):
        if seed.id == profile_id:
            return _load_override(Path(directory), seed)
    return None


def _validate_matching_values(profile: ConsultantProfile) -> None:
    if profile.grade not in GRADE_RANK:
        raise ProfileCompatibilityError("Válassz érvényes szenioritási szintet.")
    if any(language.level not in LANGUAGE_LEVEL_RANK for language in profile.languages):
        raise ProfileCompatibilityError("Minden nyelvhez válassz érvényes nyelvi szintet.")
    if profile.mentor_available and profile.mentoring_frequency not in FREQUENCY_RANK:
        raise ProfileCompatibilityError("Válaszd ki a mentorálás gyakoriságát.")

    groups = (
        ("Kompetenciák", [skill.name for skill in profile.skills]),
        ("Nyelvtudás", [language.language for language in profile.languages]),
        ("Iparági tapasztalat", profile.industry_experience),
    )
    for label, values in groups:
        normalized = [" ".join(value.casefold().split()) for value in values]
        if "" in normalized or len(set(normalized)) != len(normalized):
            raise ProfileCompatibilityError(f"{label} – az értékek legyenek kitöltve és egyediek.")


def save_profile(
    seed_path: Path | str,
    directory: Path | str,
    expected: ConsultantProfile,
    changes: dict[str, Any],
) -> ConsultantProfile:
    """Validate and atomically save edits for the profile the session opened."""
    if "id" in changes:
        raise ProfileStoreError("The profile ID cannot be edited.")
    directory = Path(directory)
    seed = next((profile for profile in load_profiles(seed_path) if profile.id == expected.id), None)
    if seed is None:
        raise ProfileStoreError("The profile is absent from the seed dataset.")

    profile = ConsultantProfile.model_validate({**profile_payload(expected), **changes})
    _validate_matching_values(profile)
    target = _profile_path(directory, expected.id)
    with _write_lock:
        if _load_override(directory, seed) != expected:
            raise ProfileConflictError("The saved profile has changed since editing started.")
        temporary_path = None
        try:
            directory.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=directory, suffix=".tmp", delete=False
            ) as temporary:
                temporary_path = Path(temporary.name)
                json.dump(profile_payload(profile), temporary, ensure_ascii=False, indent=2)
                temporary.flush()
                os.fsync(temporary.fileno())
            temporary_path.replace(target)
        except OSError:
            raise ProfileStoreError("Could not write the saved profile.") from None
        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    pass
    return profile
