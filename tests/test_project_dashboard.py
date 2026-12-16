from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from matching.loader import load_profiles, load_project_requirements
from matching.models import LanguageRequirement
from matching.project_explanations import (
    mandatory_gap_count,
    project_evidence,
)
from matching.project_scoring import rank_project_matches
from ui.project_results import NO_GAPS, format_percentage


DATA = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture
def ranked():
    requirement = load_project_requirements(DATA / "project_requirements.json")[0]
    results = rank_project_matches(load_profiles(DATA / "profiles.json"), requirement, limit=3)
    return requirement, results


@pytest.mark.parametrize(
    ("score", "label"),
    [(0.903, "90,3%"), (0.6, "60%"), (0.552, "55,2%"), (0, "0%"), (1, "100%")],
)
def test_percentage_format(score, label):
    assert format_percentage(score) == label


def test_evidence_separates_mandatory_gaps_from_preferences(ranked):
    requirement, results = ranked
    requirement = requirement.model_copy(update={
        "preferred_skills": ["SQL", "PowerPoint"],
        "language_requirements": [
            LanguageRequirement(language="angol", minimum_level="B2"),
            LanguageRequirement(language="német", minimum_level="C1"),
            LanguageRequirement(language="francia", minimum_level="B1", required=False),
        ],
    })
    result = results[0].model_copy(update={
        "matched_required_skills": ["adatvizualizáció"],
        "matched_preferred_skills": ["SQL"],
        "missing_required_skills": ["Power BI", "Power BI"],
        "missing_required_languages": ["német"],
        "warnings": ["A profil grade-je egy szinttel alacsonyabb a minimumértéknél."],
    })
    evidence = project_evidence(result, requirement)
    assert "Egyező kötelező kompetenciák: adatvizualizáció" in evidence.strengths
    assert "Teljesített kötelező nyelvi minimumok: angol B2" in evidence.strengths
    assert all("francia" not in line for line in evidence.strengths)
    assert evidence.unmatched_preferences == ("PowerPoint",)
    assert mandatory_gap_count(result) == 2
    assert any("Power BI" in gap for gap in evidence.mandatory_gaps)
    assert any("szenioritási" in gap or "minimum" in gap for gap in evidence.other_gaps)


def test_no_specific_qualification_claim_when_verified_evidence_is_missing(ranked):
    requirement, results = ranked
    requirement = requirement.model_copy(update={"industries": [], "language_requirements": []})
    result = results[0].model_copy(update={
        "matched_required_skills": [],
        "matched_preferred_skills": [],
        "matched_industries": [],
        "matched_project_roles": [],
        "seniority_role_score": 0.0,
        "missing_required_skills": [],
        "missing_required_languages": [],
    })
    evidence = project_evidence(result, requirement)
    assert not evidence.strengths
    assert mandatory_gap_count(result) == 0


@pytest.mark.parametrize("case", ["empty", "tie", "language_gap", "no_gaps"])
def test_dashboard_empty_tie_and_mandatory_warning(case):
    app = AppTest.from_string(
        "from matching.loader import load_profiles, load_project_requirements\n"
        "from matching.project_scoring import rank_project_matches\n"
        "from ui.project_results import render_project_results\n"
        f"requirement = load_project_requirements({str(DATA / 'project_requirements.json')!r})[0]\n"
        f"profiles = load_profiles({str(DATA / 'profiles.json')!r})\n"
        "top = rank_project_matches(profiles, requirement, limit=1)[0]\n"
        f"case = {case!r}\n"
        "top = top.model_copy(update={'missing_required_skills': ['Power BI'] if case == 'tie' else [], "
        "'missing_required_languages': ['angol'] if case == 'language_gap' else []})\n"
        "results = [] if case == 'empty' else [top, top] if case == 'tie' else [top]\n"
        "render_project_results(requirement, results, {})\n",
        default_timeout=15,
    ).run()
    assert not app.exception
    assert all(header.value != "Jelöltek összehasonlítása" for header in app.header)
    labels = [item.value for item in app.markdown]
    assert all("Vezetői összefoglaló" not in label for label in labels)
    if case == "empty":
        assert app.info and not app.metric and not app.warning
        assert ":blue-badge[Legjobb találat]" not in labels
        assert ":blue-badge[Legmagasabb pontszám]" not in labels
    elif case in {"tie", "language_gap"}:
        assert len(app.warning) == 2
        assert labels.count(":blue-badge[Legmagasabb pontszám]") == 1
        assert ":blue-badge[Legjobb találat]" not in labels
        assert not any("Pontszámazonosság" in text.value for text in app.text)
    else:
        assert not app.warning
        assert labels.count(":blue-badge[Legjobb találat]") == 1
        assert ":blue-badge[Legmagasabb pontszám]" not in labels
        assert any(text.value == NO_GAPS for text in app.text)
