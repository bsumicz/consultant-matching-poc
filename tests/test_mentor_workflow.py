from pathlib import Path
from uuid import uuid4

import pytest
from streamlit.testing.v1 import AppTest

from matching.loader import load_mentoring_requests, load_profiles
from matching.mentor_scoring import rank_mentor_matches
from matching.mentor_store import MentorStoreError, load_mentor_requirements, save_mentor_requirement
from matching.profile_store import load_effective_profiles, save_profile
from ui.mentor_page import NEW, SEARCH, SELECTED
from ui.mentor_requirements import FIELD
from ui.project_options import OTHER


DATA = Path(__file__).resolve().parents[1] / "data"
PROFILES = DATA / "profiles.json"
SEEDS = DATA / "mentoring_requests.json"


def _predefined_labels(requirements):
    return [NEW, *[f"Előre definiált – {request.name}" for request in requirements]]


def _open_page(tmp_path, profile_id, *, eligible_count=None, incomplete=False):
    app = AppTest.from_string(
        "from pathlib import Path\n"
        "from matching.profile_store import load_effective_profiles\n"
        "from ui.mentor_page import render_mentor_page\n"
        f"profiles = load_effective_profiles({str(PROFILES)!r}, {str(tmp_path / 'profiles')!r})\n"
        f"profile = next(item for item in profiles if item.id == {profile_id!r})\n"
        "if " + repr(incomplete) + ":\n"
        "    profile = profile.model_copy(update={'languages': [], 'skills': []})\n"
        f"if {eligible_count is not None!r}:\n"
        f"    profiles = [profile] + [item for item in profiles if item.mentor_available and item.id != profile.id][:{eligible_count}]\n"
        f"render_mentor_page(profile, profiles, Path({str(SEEDS)!r}), Path({str(tmp_path / 'mentors')!r}))\n",
        default_timeout=15,
    ).run()
    assert not app.exception
    return app


def _click(app, label):
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception


def test_latest_profile_ranking_and_editable_saved_requirement(tmp_path):
    profiles = load_profiles(PROFILES)
    owner = next(item for item in profiles if item.mentor_available)
    updated = save_profile(PROFILES, tmp_path / "profiles", owner, {
        "languages": [{"language": "Eszperantó", "level": "B2", "certificate": "", "certificate_type": ""}],
    })
    app = _open_page(tmp_path, owner.id)
    app.multiselect(key=f"{FIELD}topics").set_value(["Power BI", OTHER]).run()
    app.text_input(key=f"{FIELD}topics_custom").set_value("Egyedi téma")
    _click(app, "Hozzáadás")
    assert app.multiselect(key=f"{FIELD}languages").value == [item.language for item in updated.languages]
    app.checkbox(key=f"{FIELD}language_levels").check().run()
    app.selectbox(key=f"{FIELD}level_Eszperantó").set_value("C1")
    _click(app, "Mentorok keresése")

    search = app.session_state[SEARCH]
    effective = load_effective_profiles(PROFILES, tmp_path / "profiles")
    assert search.results == rank_mentor_matches(
        [item for item in effective if item.id != owner.id], search.requirement, limit=3,
    )
    assert len(search.results) == 3
    assert owner.id not in [item.profile_id for item in search.results]
    assert [item.value for item in app.subheader[:1]] == [f"1. {search.results[0].profile_name}"]
    assert sum(item.label == "Részletes illeszkedési értékelés" for item in app.expander) == 3
    assert sum(item.label == "Mentor profiladatai" for item in app.expander) == 3
    assert load_mentor_requirements(tmp_path / "mentors", owner.id) == []

    app.text_input(key=f"{FIELD}name").set_value("Fejlődési terv")
    _click(app, "Igény mentése")
    saved, = load_mentor_requirements(tmp_path / "mentors", owner.id)
    assert app.selectbox(key=SELECTED).value == saved.id
    assert saved.topics == ["Power BI", "Egyedi téma"]
    assert saved.language_requirements[0].minimum_level == "C1"

    app = _open_page(tmp_path, owner.id)
    app.selectbox(key=SELECTED).set_value(saved.id).run()
    assert app.multiselect(key=f"{FIELD}{saved.id}_topics").value == saved.topics
    assert app.text_input(key=f"{FIELD}{saved.id}_name").value == saved.name
    app.text_input(key=f"{FIELD}{saved.id}_name").set_value("Módosított terv")
    _click(app, "Igény mentése")
    assert load_mentor_requirements(tmp_path / "mentors", owner.id) == [
        saved.model_copy(update={"name": "Módosított terv"})
    ]
    _click(app, "Mentorok keresése")
    assert app.session_state[SEARCH].results == [
        item.model_copy(update={"request_id": saved.id}) for item in search.results
    ]
    other = next(item for item in profiles if item.id != owner.id)
    app = _open_page(tmp_path, other.id)
    assert app.selectbox(key=SELECTED).options == _predefined_labels(load_mentoring_requests(SEEDS))


def test_predefined_requirements_populate_form_and_reach_backend_intact(tmp_path):
    seeds = load_mentoring_requests(SEEDS)
    owner = load_profiles(PROFILES)[0]
    app = _open_page(tmp_path, owner.id)
    assert app.selectbox(key=SELECTED).options == _predefined_labels(seeds)

    for seed in seeds:
        app.selectbox(key=SELECTED).set_value(f"predefined:{seed.id}").run()
        assert not app.exception
        prefix = f"{FIELD}{seed.id}_"
        assert app.text_input(key=f"{prefix}name").value == seed.name
        assert app.multiselect(key=f"{prefix}topics").value == seed.topics
        assert app.selectbox(key=f"{prefix}minimum").value == seed.minimum_competence_level
        assert app.selectbox(key=f"{prefix}frequency").value == seed.frequency
        if seed.language_requirements:
            for language in seed.language_requirements:
                assert app.selectbox(key=f"{prefix}level_{language.language}").value == language.minimum_level
        else:
            assert app.multiselect(key=f"{prefix}languages").value == seed.languages
        _click(app, "Mentorok keresése")
        assert app.session_state[SEARCH].requirement == seed
    assert load_mentor_requirements(tmp_path / "mentors", owner.id) == []


def test_power_bi_result_distinguishes_evidence_from_scoring_details(tmp_path):
    owner = next(profile for profile in load_profiles(PROFILES) if profile.id == "P003")
    app = _open_page(tmp_path, owner.id)
    app.selectbox(key=SELECTED).set_value("predefined:MENTOR-001").run()
    _click(app, "Mentorok keresése")

    results = app.session_state[SEARCH].results
    assert results[0].profile_id == "P044"
    assert [heading.value for heading in app.subheader] == [
        f"{rank}. {result.profile_name}" for rank, result in enumerate(results, start=1)
    ]
    assert app.metric[0].value == "85,33%"
    assert any("Az eszközök között Power BI szerepel." in item.value for item in app.markdown)
    assert all("20%" not in item.value for item in app.markdown)
    assert any("magyar · alapértelmezett" in item.value for item in app.markdown)
    assert sum(item.label == "Teljes profil" for item in app.expander) == 3


def test_predefined_customization_saves_a_personal_copy(tmp_path):
    seed_bytes = SEEDS.read_bytes()
    seeds = load_mentoring_requests(SEEDS)
    seed = next(request for request in seeds if request.minimum_seniority)
    owner, other, *_ = load_profiles(PROFILES)
    app = _open_page(tmp_path, owner.id)
    app.selectbox(key=SELECTED).set_value(f"predefined:{seed.id}").run()
    app.text_input(key=f"{FIELD}{seed.id}_name").set_value("Saját változat")
    _click(app, "Mentés saját igényként")

    saved, = load_mentor_requirements(tmp_path / "mentors", owner.id)
    assert saved.id != seed.id
    assert saved == seed.model_copy(update={"id": saved.id, "name": "Saját változat"})
    assert app.selectbox(key=SELECTED).value == saved.id
    assert app.selectbox(key=SELECTED).options == [*_predefined_labels(seeds), "Saját – Saját változat"]
    app.selectbox(key=SELECTED).set_value(f"predefined:{seed.id}").run()
    assert app.text_input(key=f"{FIELD}{seed.id}_name").value == seed.name
    assert SEEDS.read_bytes() == seed_bytes
    assert _open_page(tmp_path, other.id).selectbox(key=SELECTED).options == _predefined_labels(seeds)


@pytest.mark.parametrize("eligible_count", [0, 2])
def test_missing_profile_data_and_fewer_eligible_mentors(tmp_path, eligible_count):
    owner = next(item for item in load_profiles(PROFILES) if item.mentor_available)
    app = _open_page(tmp_path, owner.id, eligible_count=eligible_count, incomplete=True)
    assert any("A saját profilodból hiányzik" in item.value for item in app.info)
    _click(app, "Mentorok keresése")
    assert any("Adj meg legalább" in item.value for item in app.error)
    app.multiselect(key=f"{FIELD}topics").set_value(["Power BI"])
    app.multiselect(key=f"{FIELD}languages").set_value(["magyar"])
    _click(app, "Mentorok keresése")
    assert not app.error, [item.value for item in app.error]
    assert len(app.session_state[SEARCH].results) == eligible_count
    assert all(item.profile_id != owner.id for item in app.session_state[SEARCH].results)
    assert any("nincs megjeleníthető mentor" in item.value for item in app.info) == (eligible_count == 0)


def test_store_round_trip_isolation_and_edit_requires_owned_record(tmp_path):
    request = load_mentoring_requests(SEEDS)[0].model_copy(update={"id": uuid4().hex})
    save_mentor_requirement(tmp_path, "first", request, editing=False)
    assert load_mentor_requirements(tmp_path, "first") == [request]
    assert load_mentor_requirements(tmp_path, "second") == []
    with pytest.raises(MentorStoreError):
        save_mentor_requirement(tmp_path, "second", request, editing=True)
    with pytest.raises(MentorStoreError):
        save_mentor_requirement(tmp_path, "first", request, editing=False)
