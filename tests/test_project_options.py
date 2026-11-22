from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from matching.loader import load_profiles, load_project_requirements
from ui.project_options import OTHER, collect_project_options, option_key


DATA = Path(__file__).resolve().parents[1] / "data"


def test_project_options_use_profile_and_requirement_terms_in_sorted_order():
    profiles = load_profiles(DATA / "profiles.json")
    seeds = load_project_requirements(DATA / "project_requirements.json")
    options = collect_project_options(profiles, seeds)
    for group, sample in (
        (options.skills, profiles[0].skills[0].name),
        (options.positions, seeds[0].seniority.positions[0]),
        (options.roles, seeds[0].expected_project_roles[0]),
        (options.industries, profiles[0].industry_experience[0]),
        (options.languages, seeds[0].language_requirements[0].language),
    ):
        keys = list(map(option_key, group))
        assert keys == sorted(set(keys))
        assert option_key(sample) in keys


@pytest.mark.parametrize("field", ["mandatory_skills", "preferred_skills", "positions", "expected_roles", "industries"])
def test_custom_multiselect_item_is_trimmed_deduplicated_and_removable(field):
    app = AppTest.from_string(
        "from ui.project_options import select_project_values\n"
        f"select_project_values('Mező', ['Power BI'], {field!r}, custom_label='Új érték megadása')\n",
        default_timeout=15,
    ).run()
    app.multiselect(key=field).set_value(["Power BI", OTHER]).run()
    assert app.text_input(key=f"{field}_custom").label == "Új érték megadása"
    app.button(key=f"{field}_add_custom").click().run()
    assert app.error
    app.text_input(key=f"{field}_custom").set_value("  power bi  ")
    app.button(key=f"{field}_add_custom").click().run()
    assert app.multiselect(key=field).value == ["Power BI", OTHER]
    assert any("már szerepel" in error.value for error in app.error)
    app.text_input(key=f"{field}_custom").set_value("  Belső érték  ")
    app.button(key=f"{field}_add_custom").click().run()
    assert app.multiselect(key=field).value == ["Power BI", "Belső érték"]
    assert not app.text_input
    app.multiselect(key=field).set_value(["Power BI", "Belső érték", OTHER]).run()
    assert app.text_input(key=f"{field}_custom").value == ""
    app.text_input(key=f"{field}_custom").set_value("belső   ÉRTÉK")
    app.button(key=f"{field}_add_custom").click().run()
    assert any("már szerepel" in error.value for error in app.error)
    app.multiselect(key=field).set_value(["Power BI"]).run()
    assert app.multiselect(key=field).value == ["Power BI"]
    assert "Belső érték" not in app.multiselect(key=field).options
    assert not app.exception
