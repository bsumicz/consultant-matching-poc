"""Shared PowerPoint download control for saved consultant profiles."""

import re
import unicodedata
from base64 import b64encode
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from uuid import uuid4

import streamlit as st

from cv_generation import build_general_cv, build_project_cv
from cv_generation.pptx_renderer import CVRenderError, render_cv_pptx
from matching.loader import DataLoadError
from matching.models import ConsultantProfile, ProjectRequirement
from matching.profile_store import ProfileStoreError, load_effective_profile
from matching.project_scoring import score_project_match


_TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "consultant_cv.pptx"
_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
_ERROR = "Az önéletrajz nem készíthető el. Ellenőrizd a mentett profiladatokat."
_PROFILE_SOURCE: ContextVar[tuple[Path, Path] | None] = ContextVar("cv_profile_source", default=None)
_DOWNLOAD_SCRIPT = """
export default function ({data, parentElement}) {
    const marker = parentElement.querySelector("span");
    if (marker.dataset.request === data.request) return;
    marker.dataset.request = data.request;
    const bytes = Uint8Array.from(atob(data.content), char => char.charCodeAt(0));
    const url = URL.createObjectURL(new Blob([bytes], {type: data.mime}));
    const link = document.createElement("a");
    link.href = url;
    link.download = data.filename;
    marker.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}
"""


@contextmanager
def cv_profile_source(seed: Path, overrides: Path) -> Iterator[None]:
    """Make the saved profile source available to the active page's buttons."""
    token = _PROFILE_SOURCE.set((seed, overrides))
    try:
        yield
    finally:
        _PROFILE_SOURCE.reset(token)


def _filename_component(value: str, limit: int) -> str:
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-zA-Z0-9]+", "_", ascii_value).strip("_")[:limit].rstrip("_")


def _filename(profile: ConsultantProfile, requirement: ProjectRequirement | None) -> str:
    name = _filename_component(profile.name, 80) or _filename_component(profile.id, 80) or "Tanacsado"
    if requirement is not None:
        project = _filename_component(requirement.name, 48) or _filename_component(requirement.id, 48)
        if project:
            return f"{name}_{project}_CV.pptx"
    return f"{name}_CV.pptx"


@st.cache_data(
    scope="session",
    max_entries=16,
    show_spinner=False,
    hash_funcs={
        ConsultantProfile: lambda profile: profile.model_dump_json(),
        ProjectRequirement: lambda requirement: requirement.model_dump_json(),
    },
)
def _prepare_cv(
    profile: ConsultantProfile,
    requirement: ProjectRequirement | None,
    template_path: Path,
    template_version: int,
) -> tuple[bytes | None, str | None]:
    # template_version is part of the cache key so replacing the template
    # invalidates the previously rendered bytes.
    try:
        if requirement is None:
            content = build_general_cv(profile)
        else:
            # Reuse the active request with current profile evidence. The result
            # card and its rank can outlive a saved profile edit.
            match = score_project_match(profile, requirement)
            content = build_project_cv(profile, requirement, match)
        return render_cv_pptx(content, template_path), None
    except CVRenderError as exc:
        if str(exc).startswith("CV text cannot fit"):
            return None, "Az önéletrajz szövege nem fér el a sablonban. Rövidítsd a hosszú profilmezőket."
        return None, "Az önéletrajz PowerPoint-sablonja nem használható."
    except (ValueError, OSError):
        return None, _ERROR


def _download_latest(
    source: tuple[Path, Path] | None,
    profile: ConsultantProfile,
    requirement: ProjectRequirement | None,
) -> tuple[str, bytes]:
    try:
        latest = load_effective_profile(*source, profile.id) if source is not None else profile
    except (DataLoadError, ProfileStoreError):
        raise RuntimeError("A mentett profil nem olvasható. Töltsd újra az oldalt.") from None
    if latest is None:
        raise RuntimeError("A mentett profil már nem érhető el. Töltsd újra az oldalt.")
    try:
        template_version = _TEMPLATE.stat().st_mtime_ns
    except OSError:
        raise RuntimeError("Az önéletrajz PowerPoint-sablonja nem érhető el.") from None
    data, error = _prepare_cv(latest, requirement, _TEMPLATE, template_version)
    if data is None:
        raise RuntimeError(error or _ERROR)
    return _filename(latest, requirement), data


def _send_download(key: str, filename: str, data: bytes) -> None:
    # Native deferred downloads bind their filename before invoking the callback.
    # Send the name and bytes together through Streamlit's component API.
    deliver = st.components.v2.component(
        "matchit_cv_delivery",
        html="<span hidden></span>",
        js=_DOWNLOAD_SCRIPT,
    )
    deliver(
        key=f"{key}_delivery",
        data={"request": uuid4().hex, "filename": filename, "mime": _MIME, "content": b64encode(data).decode("ascii")},
        width="content",
    )


@st.fragment
def _download_control(
    key: str,
    source: tuple[Path, Path] | None,
    profile: ConsultantProfile,
    requirement: ProjectRequirement | None,
) -> None:
    if st.button(
        "CV letöltése",
        key=key,
        icon=":material/download:",
        help="Ha a letöltés sikertelen, töltsd újra az oldalt a mentett profiladatok ellenőrzéséhez.",
    ):
        try:
            filename, data = _download_latest(source, profile, requirement)
        except RuntimeError as exc:
            st.caption(str(exc))
        else:
            _send_download(key, filename, data)


def render_cv_download(
    profile: ConsultantProfile,
    *,
    context: str,
    requirement: ProjectRequirement | None = None,
) -> None:
    key = f"cv_download_{context}_{profile.id}"
    if requirement is not None:
        key += f"_{requirement.id}"
    _download_control(key, _PROFILE_SOURCE.get(), profile, requirement)
