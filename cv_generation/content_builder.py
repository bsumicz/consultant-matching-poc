from __future__ import annotations

from dataclasses import dataclass

from matching.models import ConsultantProfile, ProjectMatchResult, ProjectRequirement
from matching.project_scoring import _normalize_text

from .models import CVContent, CVProject


@dataclass(frozen=True)
class _RelevantProject:
    project: str
    role: str
    industry: str
    year: int
    relevance: int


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


def _select_education(profile: ConsultantProfile) -> list[str]:
    education = sorted(
        profile.education,
        key=lambda item: (
            -item.end_year,
            -item.start_year,
            _normalize_text(item.institution),
            _normalize_text(item.program),
        ),
    )
    return [
        f"{item.institution} – {item.program} ({item.end_year})"
        for item in education[:2]
    ]


def _select_languages(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
) -> list[str]:
    requested = [item.language for item in requirement.language_requirements]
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
    candidates: list[_RelevantProject] = []
    seen: set[tuple[str, str, str, int]] = set()
    for experience in profile.professional_experience:
        normalized_key = (
            _normalize_text(experience.project),
            _normalize_text(experience.role),
            _normalize_text(experience.industry),
            experience.year,
        )
        if normalized_key in seen:
            continue
        seen.add(normalized_key)
        relevance = (
            (2 if _normalize_text(experience.industry) in requested_industries else 0)
            + (2 if _normalize_text(experience.role) in requested_roles else 0)
        )
        if relevance > 0:
            candidates.append(
                _RelevantProject(
                    project=experience.project,
                    role=experience.role,
                    industry=experience.industry,
                    year=experience.year,
                    relevance=relevance,
                )
            )
    candidates.sort(
        key=lambda item: (
            -item.relevance,
            -item.year,
            _normalize_text(item.project),
            _normalize_text(item.role),
            _normalize_text(item.industry),
        )
    )
    return [
        CVProject(
            project=item.project,
            details=f"{item.role} • {item.industry} • {item.year}",
        )
        for item in candidates[:3]
    ]


def _build_summary(
    profile: ConsultantProfile,
    relevant_skills: list[str],
    relevant_industries: list[str],
) -> str:
    sentences: list[str] = []
    position = profile.position.strip()
    competence_center = profile.competence_center.strip()
    if position and competence_center:
        sentences.append(
            f"{position} munkakörben dolgozik, szakterülete: {competence_center}."
        )
    elif position:
        sentences.append(f"{position} munkakörben dolgozik.")
    elif competence_center:
        sentences.append(f"Szakterülete: {competence_center}.")
    if relevant_skills:
        sentences.append(
            "A projekt szempontjából releváns kompetenciái: "
            + ", ".join(relevant_skills)
            + "."
        )
    if relevant_industries:
        sentences.append(
            "Releváns iparági tapasztalatai: "
            + ", ".join(relevant_industries)
            + "."
        )
    return " ".join(sentences)


def build_project_cv(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
    match_result: ProjectMatchResult,
) -> CVContent:
    """Build deterministic, source-backed project-specific CV content."""
    _validate_match_context(profile, requirement, match_result)
    required_text = {
        "profile.name": profile.name,
        "profile.position": profile.position,
        "profile.competence_center": profile.competence_center,
    }
    missing_text = [name for name, value in required_text.items() if not value.strip()]
    if missing_text:
        raise ValueError(f"missing required CV source text: {', '.join(missing_text)}")

    relevant_skills = _select_skills(profile, match_result)
    relevant_industries = _select_industries(profile, requirement)
    return CVContent(
        profile_id=profile.id,
        requirement_id=requirement.id,
        consultant_name=profile.name,
        position=profile.position,
        competence_center=profile.competence_center,
        relevant_skills=relevant_skills,
        tools=_select_tools(profile),
        education=_select_education(profile),
        languages=_select_languages(profile, requirement),
        project_specific_summary=_build_summary(
            profile,
            relevant_skills,
            [
                value for value in relevant_industries
                if _normalize_text(value) in _normalized_set(requirement.industries)
            ],
        ),
        selected_projects=_select_projects(profile, requirement),
        relevant_industries=relevant_industries,
    )
