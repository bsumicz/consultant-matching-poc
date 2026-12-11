from io import BytesIO
from pathlib import Path

import pytest
from pptx import Presentation
from streamlit.testing.v1 import AppTest

from cv_generation import build_general_cv, build_project_cv
from cv_generation.wording import display_label
from matching.loader import load_mentoring_requests, load_profiles, load_project_requirements
from matching.profile_store import load_effective_profiles, save_profile
from matching.project_scoring import score_project_match
from ui import cv_download
from ui.mentor_page import SEARCH as MENTOR_SEARCH, SELECTED as MENTOR_SELECTED
from ui.project_page import SEARCH as PROJECT_SEARCH, SELECTED as PROJECT_SELECTED


DATA = Path(__file__).resolve().parents[1] / "data"
PROFILES = DATA / "profiles.json"
PROJECTS = DATA / "project_requirements.json"
MENTORS = DATA / "mentoring_requests.json"


@pytest.fixture
def downloads(monkeypatch):
    captured = {}
    def capture(key, filename, data):
        captured[key] = (filename, data)

    monkeypatch.setattr(cv_download, "_send_download", capture)
    return captured


def _app(tmp_path, page):
    return AppTest.from_string(
        "from functools import partial\n"
        "from pathlib import Path\n"
        "from matching.profile_store import load_effective_profiles, save_profile\n"
        "from ui.cv_download import cv_profile_source\n"
        "from ui.profile import render_profile\n"
        "from ui.project_page import render_project_page\n"
        "from ui.mentor_page import render_mentor_page\n"
        f"seed = Path({str(PROFILES)!r})\n"
        f"overrides = Path({str(tmp_path / 'profiles')!r})\n"
        "profiles = load_effective_profiles(seed, overrides)\n"
        "owner = profiles[0]\n"
        "with cv_profile_source(seed, overrides):\n"
        f"    {page}\n",
        default_timeout=15,
    ).run()


def _download_text(app, downloads, key):
    app.button(key=key).click().run()
    assert not app.exception
    _, data = downloads[key]
    deck = Presentation(BytesIO(data))
    assert len(deck.slides) == 1
    return {shape.name: shape.text.replace("\v", " ") for shape in deck.slides[0].shapes if shape.has_text_frame}


def _click(app, label):
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception


def test_own_profile_download_uses_saved_values_and_caches_render(tmp_path, downloads, monkeypatch):
    renders = []
    render = cv_download.render_cv_pptx

    def count_render(content, template):
        renders.append(content.consultant_name)
        return render(content, template)

    monkeypatch.setattr(cv_download, "render_cv_pptx", count_render)
    profile = load_profiles(PROFILES)[0]
    edited = save_profile(PROFILES, tmp_path / "profiles", profile, {"name": "Minta tanácsadó"})
    app = _app(tmp_path, "render_profile(owner, partial(save_profile, seed, overrides))")
    assert not app.exception
    key = f"cv_download_own_profile_{profile.id}"
    assert app.button(key=key).label == "CV letöltése"
    assert _download_text(app, downloads, key)["CONSULTANT_NAME"] == edited.name
    assert downloads[key][0] == "Minta_tanacsado_CV.pptx"
    app.run()
    assert renders == [edited.name]
    updated = save_profile(PROFILES, tmp_path / "profiles", edited, {"name": "Frissített demóprofil"})
    assert _download_text(app, downloads, key)["CONSULTANT_NAME"] == updated.name
    assert renders == [edited.name, updated.name]
    assert downloads[key][0] == "Frissitett_demoprofil_CV.pptx"


def test_project_cards_export_active_requirement_and_keep_results(tmp_path, downloads):
    first, second, *_ = load_project_requirements(PROJECTS)
    app = _app(tmp_path, f"render_project_page(profiles, Path({str(PROJECTS)!r}), Path({str(tmp_path / 'projects')!r}))")
    app.selectbox(key=PROJECT_SELECTED).set_value(first.id).run()
    _click(app, "Tanácsadók keresése")
    search = app.session_state[PROJECT_SEARCH]
    assert sum(button.label == "CV letöltése" for button in app.button) == len(search.results)
    for result in search.results:
        key = f"cv_download_project_{result.profile_id}_{first.id}"
        profile = next(p for p in load_profiles(PROFILES) if p.id == result.profile_id)
        expected = build_project_cv(profile, first, result)
        assert _download_text(app, downloads, key)["PROJECT_1"] == display_label(expected.project_1)

    profile = next(p for p in load_profiles(PROFILES) if p.id == search.results[0].profile_id)
    updated = save_profile(PROFILES, tmp_path / "profiles", profile, {
        "name": "Módosított demóprofil",
        "professional_experience": [],
    })
    key = f"cv_download_project_{profile.id}_{first.id}"
    current = _download_text(app, downloads, key)
    assert current["CONSULTANT_NAME"] == updated.name
    assert downloads[key][0].startswith("Modositott_demoprofil_")
    expected = build_project_cv(updated, first, score_project_match(updated, first))
    assert current["PROJECT_1"] == expected.project_1 == ""
    assert app.session_state[PROJECT_SEARCH] == search
    assert app.selectbox(key=PROJECT_SELECTED).value == first.id

    app.selectbox(key=PROJECT_SELECTED).set_value(second.id).run()
    assert not any(button.label == "CV letöltése" for button in app.button)
    _click(app, "Tanácsadók keresése")
    assert all(button.key.endswith(f"_{second.id}") for button in app.button if button.label == "CV letöltése")


def test_mentor_cards_export_general_cvs(tmp_path, downloads):
    profile = next(p for p in load_profiles(PROFILES)[1:] if p.mentor_available)
    save_profile(PROFILES, tmp_path / "profiles", profile, {"name": "Mentor demóprofil"})
    app = _app(
        tmp_path, f"render_mentor_page(owner, profiles, Path({str(MENTORS)!r}), Path({str(tmp_path / 'mentors')!r}))",
    )
    requirement = load_mentoring_requests(MENTORS)[0]
    selection = f"predefined:{requirement.id}"
    app.selectbox(key=MENTOR_SELECTED).set_value(selection).run()
    _click(app, "Mentorok keresése")
    search = app.session_state[MENTOR_SEARCH]
    assert sum(button.label == "CV letöltése" for button in app.button) == len(search.results) > 0
    profiles = {p.id: p for p in load_effective_profiles(PROFILES, tmp_path / "profiles")}
    for result in search.results:
        actual = _download_text(app, downloads, f"cv_download_mentor_{result.profile_id}")
        expected = build_general_cv(profiles[result.profile_id])
        assert actual["CONSULTANT_NAME"] == expected.consultant_name
        assert actual["PROJECT_1"] == display_label(expected.project_1)
        assert "PROJECT_SPECIFIC_SUMMARY" not in actual
    app.run()
    assert app.session_state[MENTOR_SEARCH] == search
    assert app.selectbox(key=MENTOR_SELECTED).value == selection


def test_generation_error_keeps_profile_page_usable(tmp_path, downloads, monkeypatch):
    def fail(content, template):
        raise cv_download.CVRenderError("CV text cannot fit in CONSULTANT_NAME at a readable size.")

    monkeypatch.setattr(cv_download, "render_cv_pptx", fail)
    app = _app(tmp_path, "render_profile(owner, partial(save_profile, seed, overrides))")
    assert not app.exception
    _click(app, "CV letöltése")
    assert not downloads
    assert any("Az önéletrajz szövege nem fér el" in caption.value for caption in app.caption)
    assert any(button.label == "Profil szerkesztése" for button in app.button)
