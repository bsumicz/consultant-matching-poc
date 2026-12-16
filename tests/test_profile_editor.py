from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from matching import profile_store
from matching.loader import load_profiles
from ui.profile_editor import EDIT_SESSION


ROOT = Path(__file__).resolve().parents[1]
SEED_PATH = ROOT / "data" / "profiles.json"
UI_TIMEOUT = 15


@pytest.fixture
def profile_app(tmp_path, monkeypatch):
    load = profile_store.load_effective_profiles
    save = profile_store.save_profile
    monkeypatch.setattr(profile_store, "load_effective_profiles", lambda seed, _: load(seed, tmp_path))
    monkeypatch.setattr(
        profile_store, "save_profile", lambda seed, _, baseline, changes: save(seed, tmp_path, baseline, changes)
    )
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=UI_TIMEOUT), tmp_path, load


def click(app, label):
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception


def open_profile(app, profile_id):
    app.run()
    app.selectbox[0].set_value(profile_id).run()
    click(app, "Belépés")
    click(app, "Profilom megnyitása")


def test_add_remove_and_edit_nested_fields_then_reload(profile_app):
    app, directory, load = profile_app
    original = load_profiles(SEED_PATH)[0]
    open_profile(app, original.id)
    click(app, "Profil szerkesztése")
    assert all("azonosító" not in field.label.lower() for field in app.text_input)
    assert "id" not in app.session_state[EDIT_SESSION].draft

    next(button for button in app.button if (button.key or "").endswith("_skills_0_remove")).click().run()
    next(button for button in app.button if (button.key or "").endswith("_skills_add")).click().run()
    last_index = len(original.skills) - 1
    next(field for field in app.text_input if field.key.endswith(f"_skills_{last_index}_name")).set_value("Demókompetencia")
    next(field for field in app.number_input if field.key.endswith(f"_skills_{last_index}_level")).set_value(4)
    next(field for field in app.text_input if field.key.endswith("_languages_0_certificate")).set_value("Demóigazolás")
    click(app, "Módosítások mentése")
    assert app.success
    updated = load(SEED_PATH, directory)[0]
    assert updated.skills[:-1] == original.skills[1:]
    assert updated.skills[-1].name == "Demókompetencia"
    assert updated.skills[-1].level == 4
    assert updated.languages[0].certificate == "Demóigazolás"

    restarted = AppTest.from_file(str(ROOT / "app.py"), default_timeout=UI_TIMEOUT)
    open_profile(restarted, original.id)
    assert any("Demókompetencia" in bar.proto.text for bar in restarted.get("progress"))


def test_cancel_and_logout_discard_edit_state(profile_app):
    app, directory, load = profile_app
    first, second, *_ = load_profiles(SEED_PATH)
    open_profile(app, first.id)
    for action in ("Mégse", "Kijelentkezés"):
        click(app, "Profil szerkesztése")
        next(field for field in app.text_input if field.key.endswith("_name")).set_value("Demóváltozat")
        click(app, action)
        assert EDIT_SESSION not in app.session_state
        assert not list(directory.iterdir())
    open_profile(app, second.id)
    assert app.title[0].value == second.name
    assert load(SEED_PATH, directory)[:2] == [first, second]
