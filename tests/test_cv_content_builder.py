from copy import deepcopy
from pathlib import Path

import pytest

from cv_generation import CVContent, build_project_cv
from matching.loader import load_profiles, load_project_requirements
from matching.project_scoring import score_project_match


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROFILES_PATH = PROJECT_ROOT / "data" / "profiles.json"
PROJECTS_PATH = PROJECT_ROOT / "data" / "project_requirements.json"


@pytest.fixture(scope="module")
def data():
    return load_profiles(PROFILES_PATH), load_project_requirements(PROJECTS_PATH)


def _find_pair(data, predicate):
    profiles, requirements = data
    for profile in profiles:
        for requirement in requirements:
            result = score_project_match(profile, requirement)
            if predicate(result):
                return profile, requirement, result
    raise AssertionError("No suitable dataset pair found")


def test_builder_rejects_mismatched_context_ids(data):
    profile, requirement, result = _find_pair(data, lambda value: True)
    mismatched = result.model_copy(update={"profile_id": "P999"})

    with pytest.raises(ValueError, match="profile_id"):
        build_project_cv(profile, requirement, mismatched)

    mismatched = result.model_copy(update={"requirement_id": "PROJ-999"})
    with pytest.raises(ValueError, match="requirement_id"):
        build_project_cv(profile, requirement, mismatched)


def test_builder_rejects_claimed_matches_not_supported_by_source(data):
    profile, requirement, result = _find_pair(data, lambda value: True)
    forged = result.model_copy(update={"matched_required_skills": ["not a skill"]})

    with pytest.raises(ValueError, match="matched_required_skills"):
        build_project_cv(profile, requirement, forged)


def test_builder_prioritizes_required_skills_and_preserves_source_values(data):
    profile, requirement, result = _find_pair(
        data,
        lambda value: bool(value.matched_required_skills and value.matched_preferred_skills),
    )
    content = build_project_cv(profile, requirement, result)
    required = {_name.casefold() for _name in result.matched_required_skills}
    preferred = {_name.casefold() for _name in result.matched_preferred_skills}

    assert content.relevant_skills
    required_count = sum(skill.casefold() in required for skill in content.relevant_skills)
    preferred_count = sum(skill.casefold() in preferred for skill in content.relevant_skills)
    assert required_count >= 1
    assert content.relevant_skills.index(next(
        skill for skill in content.relevant_skills if skill.casefold() in required
    )) < content.relevant_skills.index(next(
        skill for skill in content.relevant_skills if skill.casefold() in preferred
    ))
    assert required_count + preferred_count == len(content.relevant_skills)


def test_builder_selects_only_positive_relevance_projects(data):
    profile, requirement, result = _find_pair(
        data,
        lambda value: bool(value.matched_project_roles or value.matched_industries),
    )
    content = build_project_cv(profile, requirement, result)
    requested_industries = {value.casefold() for value in requirement.industries}
    requested_roles = {value.casefold() for value in requirement.expected_project_roles}

    assert len(content.selected_projects) <= 3
    for project in content.selected_projects:
        details = project.details.casefold()
        assert any(value in details for value in requested_industries | requested_roles)


def test_builder_formats_and_limits_exportable_sections(data):
    profile, requirement, result = _find_pair(data, lambda value: True)
    content = build_project_cv(profile, requirement, result)

    assert len(content.relevant_skills) <= 6
    assert len(content.tools) <= 6
    assert len(content.education) <= 2
    assert len(content.languages) <= 4
    assert len(content.selected_projects) <= 3
    assert len(content.relevant_industries) <= 4
    assert content.consultant_name == profile.name
    assert content.position == profile.position
    assert content.competence_center == profile.competence_center
    assert all("grade" not in value.casefold() for value in content.project_specific_summary.split())


def test_builder_changes_project_focus_for_different_requirements(data):
    profile, first_requirement, first_result = _find_pair(
        data,
        lambda value: bool(value.matched_required_skills or value.matched_project_roles),
    )
    requirements = data[1]
    second_requirement = next(item for item in requirements if item.id != first_requirement.id)
    second_result = score_project_match(profile, second_requirement)

    first = build_project_cv(profile, first_requirement, first_result)
    second = build_project_cv(profile, second_requirement, second_result)

    assert first.requirement_id != second.requirement_id
    assert first.model_dump() != second.model_dump()


def test_builder_is_deterministic_and_does_not_mutate_inputs(data):
    profile, requirement, result = _find_pair(data, lambda value: True)
    profile_before = deepcopy(profile.model_dump())
    requirement_before = deepcopy(requirement.model_dump())
    result_before = deepcopy(result.model_dump())

    first = build_project_cv(profile, requirement, result)
    second = build_project_cv(profile, requirement, result)

    assert first == second
    assert first is not second
    assert profile.model_dump() == profile_before
    assert requirement.model_dump() == requirement_before
    assert result.model_dump() == result_before


def test_dataset_wide_content_generation(data):
    profiles, requirements = data
    selected_project_distribution = {0: 0, 1: 0, 2: 0, 3: 0}
    without_matched_skills = 0
    maximums = {
        "relevant_skills": 0,
        "tools": 0,
        "education": 0,
        "languages": 0,
        "selected_projects": 0,
        "relevant_industries": 0,
    }
    successful = 0

    for profile in profiles:
        for requirement in requirements:
            result = score_project_match(profile, requirement)
            content = build_project_cv(profile, requirement, result)
            successful += 1
            selected_project_distribution[len(content.selected_projects)] += 1
            without_matched_skills += not content.relevant_skills
            for field_name in maximums:
                maximums[field_name] = max(maximums[field_name], len(getattr(content, field_name)))
            assert content.profile_id == profile.id
            assert content.requirement_id == requirement.id

    assert len(profiles) == 50
    assert len(requirements) == 8
    assert successful == 400
    assert sum(selected_project_distribution.values()) == 400
    assert set(selected_project_distribution) == {0, 1, 2, 3}
    assert without_matched_skills >= 0
    assert maximums["relevant_skills"] <= 6
    assert maximums["tools"] <= 6
    assert maximums["education"] <= 2
    assert maximums["languages"] <= 4
    assert maximums["selected_projects"] <= 3
    assert maximums["relevant_industries"] <= 4
