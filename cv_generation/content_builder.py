from __future__ import annotations

from typing import Literal

from matching.models import ConsultantProfile, ProfessionalExperience, ProjectMatchResult, ProjectRequirement
from matching.project_scoring import _normalize_text

from .models import CVCareerEntry, CVContent, CVEducation, CVProject
from .wording import build_summary, reliable_specialization


def _format_period(
    start: int | None, end: int | Literal["jelenleg"] | None, year: int | None = None,
) -> str:
    if start is not None and end is not None:
        return f"{start}–{end}"
    if end == "jelenleg":
        return f"{year} (jelenleg)" if year is not None else "jelenleg"
    recorded_year = next((value for value in (start, end, year) if value is not None), None)
    return str(recorded_year) if recorded_year is not None else ""


def _normalized_set(values: list[str]) -> set[str]:
    return {_normalize_text(value) for value in values}


def _ensure_unique_claims(values: list[str], field_name: str) -> None:
    normalized = [_normalize_text(value) for value in values]
    if len(normalized) != len(set(normalized)):
        raise ValueError(f"{field_name} contains duplicate values")


def _validate_match_context(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
    match_result: ProjectMatchResult,
) -> None:
    if match_result.profile_id != profile.id:
        raise ValueError(
            "match_result.profile_id does not match profile.id: "
            f"{match_result.profile_id!r} != {profile.id!r}"
        )
    if match_result.requirement_id != requirement.id:
        raise ValueError(
            "match_result.requirement_id does not match requirement.id: "
            f"{match_result.requirement_id!r} != {requirement.id!r}"
        )

    profile_skills = _normalized_set([skill.name for skill in profile.skills])
    required_skills = _normalized_set(requirement.mandatory_skills)
    preferred_skills = _normalized_set(requirement.preferred_skills)
    for field_name, values, allowed in (
        ("matched_required_skills", match_result.matched_required_skills, required_skills),
        ("matched_preferred_skills", match_result.matched_preferred_skills, preferred_skills),
    ):
        _ensure_unique_claims(values, field_name)
        for value in values:
            normalized = _normalize_text(value)
            if normalized not in allowed or normalized not in profile_skills:
                raise ValueError(f"{field_name} contains an unsupported match: {value!r}")

    _ensure_unique_claims(match_result.missing_required_skills, "missing_required_skills")
    for value in match_result.missing_required_skills:
        normalized = _normalize_text(value)
        if normalized not in required_skills or normalized in profile_skills:
            raise ValueError(f"missing_required_skills contains an inconsistent value: {value!r}")

    profile_industries = _normalized_set(profile.industry_experience)
    requested_industries = _normalized_set(requirement.industries)
    _ensure_unique_claims(match_result.matched_industries, "matched_industries")
    for value in match_result.matched_industries:
        normalized = _normalize_text(value)
        if normalized not in profile_industries or normalized not in requested_industries:
            raise ValueError(f"matched_industries contains an unsupported match: {value!r}")

    profile_roles = _normalized_set([experience.role for experience in profile.professional_experience])
    requested_roles = _normalized_set(requirement.expected_project_roles)
    _ensure_unique_claims(match_result.matched_project_roles, "matched_project_roles")
    for value in match_result.matched_project_roles:
        normalized = _normalize_text(value)
        if normalized not in profile_roles or normalized not in requested_roles:
            raise ValueError(f"matched_project_roles contains an unsupported match: {value!r}")

    language_names = {
        _normalize_text(language.language)
        for language in requirement.language_requirements
    }
    _ensure_unique_claims(match_result.missing_required_languages, "missing_required_languages")
    for value in match_result.missing_required_languages:
        if _normalize_text(value) not in language_names:
            raise ValueError(f"missing_required_languages contains an unsupported value: {value!r}")


def _find_profile_skills(
    profile: ConsultantProfile,
    claimed_names: list[str],
) -> list[tuple[str, int]]:
    claimed = _normalized_set(claimed_names)
    return [
        (skill.name, skill.level)
        for skill in profile.skills
        if _normalize_text(skill.name) in claimed
    ]


def _select_skills(
    profile: ConsultantProfile,
    match_result: ProjectMatchResult,
) -> list[str]:
    selected: list[str] = []
    seen: set[str] = set()
    for claimed_names in (
        match_result.matched_required_skills,
        match_result.matched_preferred_skills,
    ):
        candidates = _find_profile_skills(profile, claimed_names)
        candidates.sort(key=lambda item: (-item[1], _normalize_text(item[0])))
        for name, _ in candidates:
            normalized = _normalize_text(name)
            if normalized not in seen:
                selected.append(name)
                seen.add(normalized)
            if len(selected) == 6:
                return selected
    return selected


def _deduplicate_source_values(values: list[str], limit: int) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        normalized = _normalize_text(value)
        if normalized not in seen:
            result.append(value)
            seen.add(normalized)
        if len(result) == limit:
            break
    return result


def _select_tools(profile: ConsultantProfile) -> list[str]:
    return _deduplicate_source_values(profile.tools, 6)


def _career_recency(start: int | None, end: int | Literal["jelenleg"] | None) -> tuple[bool, int, int]:
    latest = end if isinstance(end, int) else start or 0
    return end != "jelenleg", -latest, -(start or 0)


def _select_education(profile: ConsultantProfile) -> list[CVEducation]:
    education = sorted(
        profile.education,
        key=lambda item: (
            *_career_recency(item.start_year, item.end_year),
            _normalize_text(item.institution),
            _normalize_text(item.program),
        ),
    )
    return [
        CVEducation(
            institution=item.institution,
            degree=item.program,
            period=_format_period(item.start_year, item.end_year),
        )
        for item in education[:2]
    ]


def _select_career_history(profile: ConsultantProfile) -> list[CVCareerEntry]:
    def entries(records):
        return sorted(
            (record for record in records if record[2].strip() or record[3].strip()),
            key=key,
        )

    def key(record):
        start, end, organization, description = record
        return (*_career_recency(start, end), _normalize_text(organization), _normalize_text(description))

    employment = entries(
        (item.start_year, item.end_year, item.employer, item.position)
        for item in profile.employment
    )
    education = entries(
        (item.start_year, item.end_year, item.institution, item.program)
        for item in profile.education
    )
    selected = sorted(employment[:3] + education[:2], key=key)
    return [
        CVCareerEntry(organization=organization, description=description, period=_format_period(start, end))
        for start, end, organization, description in selected
    ]


def _select_languages(
    profile: ConsultantProfile,
    requirement: ProjectRequirement | None = None,
) -> list[str]:
    requested = [item.language for item in requirement.language_requirements] if requirement else []
    requested_normalized = _normalized_set(requested)
    # Keep non-requested languages in their original profile order.
    requested_items = [
        item for item in profile.languages
        if _normalize_text(item.language) in requested_normalized
    ]
    requested_items.sort(
        key=lambda item: next(
            index for index, name in enumerate(requested)
            if _normalize_text(name) == _normalize_text(item.language)
        )
    )
    remaining_items = [
        item for item in profile.languages
        if _normalize_text(item.language) not in requested_normalized
    ]
    return _deduplicate_source_values(
        [f"{item.language} – {item.level}" for item in requested_items + remaining_items],
        4,
    )


def _select_industries(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
) -> list[str]:
    requested = _normalized_set(requirement.industries)
    matching = [
        value for value in profile.industry_experience
        if _normalize_text(value) in requested
    ]
    remaining = [
        value for value in profile.industry_experience
        if _normalize_text(value) not in requested
    ]
    return _deduplicate_source_values(matching + remaining, 4)


def _select_projects(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
) -> list[CVProject]:
    requested_industries = _normalized_set(requirement.industries)
    requested_roles = _normalized_set(requirement.expected_project_roles)
    candidates: list[tuple[int, ProfessionalExperience]] = []
    for experience in _distinct_projects(profile):
        relevance = (
            (2 if _normalize_text(experience.industry) in requested_industries else 0)
            + (2 if _normalize_text(experience.role) in requested_roles else 0)
        )
        if relevance > 0:
            candidates.append((relevance, experience))
    candidates.sort(
        key=lambda item: (
            -item[0],
            *_project_recency(item[1]),
            _normalize_text(item[1].project),
            _normalize_text(item[1].role),
            _normalize_text(item[1].industry),
        )
    )
    return [_build_project_entry(item) for _, item in candidates[:3]]


def _project_recency(item: ProfessionalExperience) -> tuple[bool, int]:
    latest = item.end_year if isinstance(item.end_year, int) else item.year or item.start_year or 0
    return item.end_year != "jelenleg", -latest


def _distinct_projects(profile: ConsultantProfile) -> list[ProfessionalExperience]:
    projects = {}
    for item in profile.professional_experience:
        key = (
            _normalize_text(item.project),
            _normalize_text(item.role),
            _normalize_text(item.industry),
            _format_period(item.start_year, item.end_year, item.year),
        )
        if item.project.strip():
            projects.setdefault(key, item)
    return list(projects.values())


def _build_project_entry(item: ProfessionalExperience) -> CVProject:
    period = _format_period(item.start_year, item.end_year, item.year)
    details = " • ".join(value for value in (item.role.strip(), item.industry.strip(), period) if value)
    return CVProject(project=item.project, details=details, role=item.role.strip())


def _validate_profile_identity(profile: ConsultantProfile) -> None:
    required_text = {
        "profile.name": profile.name,
        "profile.position": profile.position,
    }
    missing_text = [name for name, value in required_text.items() if not value.strip()]
    if missing_text:
        raise ValueError(f"missing required CV source text: {', '.join(missing_text)}")


def build_general_cv(profile: ConsultantProfile, *, given_name: str | None = None) -> CVContent:
    """Build a professional CV using profile order and recent project experience."""
    _validate_profile_identity(profile)
    skills = _deduplicate_source_values([skill.name for skill in profile.skills], 6)
    industries = _deduplicate_source_values(profile.industry_experience, 4)
    experiences = sorted(_distinct_projects(profile), key=_project_recency)
    projects = [_build_project_entry(item) for item in experiences[:3]]
    return CVContent(
        profile_id=profile.id,
        requirement_id="general",
        consultant_name=profile.name,
        position=profile.position,
        competence_center=reliable_specialization(skills),
        relevant_skills=skills,
        tools=_select_tools(profile),
        education=_select_education(profile),
        career_history=_select_career_history(profile),
        languages=_select_languages(profile),
        project_specific_summary=build_summary(
            full_name=profile.name, position=profile.position, skills=skills,
            projects=projects, industries=industries, given_name=given_name,
        ),
        selected_projects=projects,
        relevant_industries=industries,
    )


def build_project_cv(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
    match_result: ProjectMatchResult,
    *,
    given_name: str | None = None,
) -> CVContent:
    """Build deterministic, source-backed project-specific CV content."""
    _validate_match_context(profile, requirement, match_result)
    _validate_profile_identity(profile)

    relevant_skills = _select_skills(profile, match_result)
    relevant_industries = _select_industries(profile, requirement)
    matched_industries = _normalized_set(requirement.industries)
    summary_industries = [value for value in relevant_industries if _normalize_text(value) in matched_industries]
    projects = _select_projects(profile, requirement)
    profile_skills = [skill.name for skill in profile.skills]
    return CVContent(
        profile_id=profile.id,
        requirement_id=requirement.id,
        consultant_name=profile.name,
        position=profile.position,
        competence_center=reliable_specialization(relevant_skills or profile_skills),
        relevant_skills=relevant_skills,
        tools=_select_tools(profile),
        education=_select_education(profile),
        career_history=_select_career_history(profile),
        languages=_select_languages(profile, requirement),
        project_specific_summary=build_summary(
            full_name=profile.name, position=profile.position, skills=relevant_skills or profile_skills,
            projects=projects,
            industries=summary_industries or relevant_industries,
            given_name=given_name,
        ),
        selected_projects=projects,
        relevant_industries=relevant_industries,
    )
