from pathlib import Path

from streamlit.testing.v1 import AppTest

from matching.loader import load_profiles, load_project_requirements
from matching.profile_store import load_effective_profiles, save_profile
from matching.project_scoring import rank_project_matches
from matching.project_store import load_effective_project_requirements
from ui.project_options import OTHER
from ui.project_page import MODE, NEW, SEARCH, SELECTED
from ui.project_results import STATUS, format_percentage


ROOT = Path(__file__).resolve().parents[1]
PROJECTS = ROOT / "data" / "project_requirements.json"
PROFILES = ROOT / "data" / "profiles.json"


def _click(app, label):
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception


def _open_project_page(tmp_path):
    app = AppTest.from_string(
        "from ui.project_page import render_project_page\n"
        "from matching.profile_store import load_effective_profiles\n"
        "from pathlib import Path\n"
        f"profiles = load_effective_profiles({str(PROFILES)!r}, {str(tmp_path / 'profiles')!r})\n"
        f"render_project_page(profiles, Path({str(PROJECTS)!r}), Path({str(tmp_path / 'projects')!r}))\n",
        default_timeout=15,
    ).run()
    assert not app.exception
    return app


def test_existing_requirement_ranks_latest_profiles_and_opens_read_only_view(tmp_path):
    profiles = load_profiles(PROFILES)
    first, second, *_ = load_project_requirements(PROJECTS)
    baseline_top = rank_project_matches(profiles, first, limit=3)[0]
    profile = next(profile for profile in profiles if profile.id == baseline_top.profile_id)
    updated = save_profile(PROFILES, tmp_path / "profiles", profile, {"name": "Demó Álprofil"})

    app = _open_project_page(tmp_path)
    app.selectbox(key=SELECTED).set_value(first.id).run()
    _click(app, "Tanácsadók keresése")
    effective = load_effective_profiles(PROFILES, tmp_path / "profiles")
    expected = rank_project_matches(effective, first, limit=3)
    assert app.session_state[SEARCH].results == expected
    assert [heading.value for heading in app.subheader][-3:] == [result.profile_name for result in expected]
    assert [metric.value for metric in app.metric] == [
        format_percentage(result.total_score) for result in expected
    ]
    assert all(
        any(STATUS[result.status][0] in item.value for item in app.markdown)
        for result in expected
    )
    assert any(result.profile_name == updated.name for result in expected)

    app.button(key=f"project_view_{updated.id}").click().run()
    assert not app.exception
    assert any(title.value == updated.name for title in app.title)
    assert "Profil szerkesztése" not in [button.label for button in app.button]
    _click(app, "Vissza az eredményekhez")
    assert app.session_state[SEARCH].results == expected
    assert app.selectbox(key=SELECTED).value == first.id

    app.selectbox(key=SELECTED).set_value(second.id).run()
    assert SEARCH not in app.session_state
    assert not app.metric


def test_new_requirement_validation_search_save_and_restart(tmp_path):
    app = _open_project_page(tmp_path)
    app.segmented_control(key=MODE).set_value(NEW).run()
    _click(app, "Projektigény mentése")
    assert app.error
    assert not (tmp_path / "projects").exists()

    app.text_input(key="project_name").set_value("Belső demóigény")
    app.text_area(key="project_description").set_value("Szintetikus projektigény")
    app.multiselect(key="project_mandatory_skills").set_value(["Power BI", "adatvizualizáció", OTHER]).run()
    app.text_input(key="project_mandatory_skills_custom").set_value("  Egyedi demókompetencia  ")
    app.button(key="project_mandatory_skills_add_custom").click().run()
    app.multiselect(key="project_positions").set_value(["tanácsadó"])
    app.multiselect(key="project_expected_roles").set_value(["önálló munkacsomag-felelős"])
    app.selectbox(key="project_minimum_grade").set_value("T1")
    next(field for field in app.selectbox if field.key.startswith("project_language_")).set_value("angol")
    next(field for field in app.selectbox if field.key.startswith("project_level_")).set_value("B2")
    _click(app, "Nyelvi követelmény hozzáadása")
    language_key = [field.key for field in app.selectbox if field.key.startswith("project_language_")][1]
    row = language_key.removeprefix("project_language_")
    app.selectbox(key=language_key).set_value("angol")
    app.selectbox(key=f"project_level_{row}").set_value("B1")
    _click(app, "Tanácsadók keresése")
    assert any("Egy nyelv csak egyszer" in error.value for error in app.error)
    app.selectbox(key=language_key).set_value(OTHER).run()
    app.text_input(key=f"{language_key}_custom").set_value("Eszperantó")
    app.button(key=f"{language_key}_add_custom").click().run()
    app.checkbox(key=f"project_required_{row}").uncheck()
    _click(app, "Nyelvi követelmény hozzáadása")
    _click(app, "3. nyelv eltávolítása")
    app.number_input(key="project_weight_mandatory_skills").set_value(51)
    _click(app, "Projektigény mentése")
    assert any("101%" in item.value for item in app.text)
    assert any("pontosan 100%" in error.value for error in app.error)
    _click(app, "Tanácsadók keresése")
    assert SEARCH not in app.session_state
    app.number_input(key="project_weight_mandatory_skills").set_value(50)

    _click(app, "Tanácsadók keresése")
    assert not (tmp_path / "projects").exists()
    searched = app.session_state[SEARCH]
    assert searched.requirement.name == "Belső demóigény"
    assert searched.requirement.mandatory_skills[-1] == "Egyedi demókompetencia"
    assert searched.requirement.language_requirements[-1].language == "Eszperantó"
    assert not searched.requirement.language_requirements[-1].required
    assert searched.results == rank_project_matches(load_profiles(PROFILES), searched.requirement, limit=3)
    app.text_input(key="project_name").set_value("Mentett demóigény").run()
    assert SEARCH not in app.session_state

    _click(app, "Projektigény mentése")
    saved = load_effective_project_requirements(PROJECTS, tmp_path / "projects")[-1]
    assert app.success
    assert app.selectbox(key=SELECTED).value == saved.id
    assert saved.name == "Mentett demóigény"
    assert saved.weights.mandatory_skills == 0.5
    assert saved.mandatory_skills == searched.requirement.mandatory_skills
    assert saved.language_requirements == searched.requirement.language_requirements
    assert any("Egyedi demókompetencia" in item.value for item in app.markdown)

    restarted = _open_project_page(tmp_path)
    restarted.selectbox(key=SELECTED).set_value(saved.id).run()
    _click(restarted, "Tanácsadók keresése")
    assert restarted.session_state[SEARCH].results == rank_project_matches(
        load_profiles(PROFILES), saved, limit=3
    )
    restarted.segmented_control(key=MODE).set_value(NEW).run()
    assert "Egyedi demókompetencia" not in restarted.multiselect(key="project_mandatory_skills").options
    language = next(field for field in restarted.selectbox if field.key.startswith("project_language_"))
    assert "Eszperantó" not in language.options
