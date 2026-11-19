from __future__ import annotations

from statistics import mean

from matching.models import (
    ConsultantProfile,
    ProjectMatchResult,
    ProjectRequirement,
    ScoreComponent,
)


GRADE_RANK = {
    "j1": 1,
    "j2": 2,
    "t1": 3,
    "t2": 4,
    "t3": 5,
    "v1": 6,
    "v2": 7,
    "v3": 8,
    "pr": 9,
    "pa": 10,
}

LANGUAGE_LEVEL_RANK = {
    "a1": 1,
    "a2": 2,
    "b1": 3,
    "b2": 4,
    "c1": 5,
    "c2": 6,
}


def _normalize_text(value: str) -> str:
    return " ".join(value.strip().casefold().split())


def _mean_or_error(scores: list[float], description: str) -> float:
    if not scores:
        raise ValueError(f"{description} must not be empty")
    return mean(scores)


def _profile_skill_levels(profile: ConsultantProfile) -> dict[str, int]:
    profile_skills: dict[str, int] = {}
    for skill in profile.skills:
        normalized_name = _normalize_text(skill.name)
        if normalized_name in profile_skills:
            raise ValueError(
                f"profile {profile.id} contains duplicate normalized profile skill "
                f"name: {normalized_name}"
            )
        profile_skills[normalized_name] = skill.level
    return profile_skills


def _score_skills(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
) -> tuple[float, list[str], list[str]]:
    if not requirement.mandatory_skills:
        raise ValueError("mandatory skills cannot be empty")

    profile_skills = _profile_skill_levels(profile)

    partial_scores: list[float] = []
    matched: list[str] = []
    missing: list[str] = []
    for required_skill in requirement.mandatory_skills:
        normalized_name = _normalize_text(required_skill)
        level = profile_skills.get(normalized_name)
        if level is None:
            partial_scores.append(0.0)
            missing.append(required_skill)
        else:
            partial_scores.append(level / 5.0)
            matched.append(required_skill)

    return mean(partial_scores), matched, missing


def _match_preferred_skills(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
) -> list[str]:
    profile_skills = _profile_skill_levels(profile)
    return [
        preferred_skill
        for preferred_skill in requirement.preferred_skills
        if _normalize_text(preferred_skill) in profile_skills
    ]


def _score_industry(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
) -> tuple[float, list[str]]:
    required_industries = {
        _normalize_text(industry) for industry in requirement.industries
    }
    matched_normalized: set[str] = set()
    matched: list[str] = []
    for industry in profile.industry_experience:
        normalized_industry = _normalize_text(industry)
        if normalized_industry in required_industries and normalized_industry not in matched_normalized:
            matched.append(industry)
            matched_normalized.add(normalized_industry)
    return (1.0 if not requirement.industries or matched else 0.0), matched


def _rank_or_error(value: str, ranking: dict[str, int], description: str) -> int:
    normalized = _normalize_text(value)
    try:
        return ranking[normalized]
    except KeyError as exc:
        raise ValueError(f"unknown {description}: {value}") from exc


def _score_seniority_and_role(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
) -> tuple[float, str, str, list[str]]:
    minimum_rank = _rank_or_error(
        requirement.seniority.minimum_grade,
        GRADE_RANK,
        "minimum grade",
    )
    profile_rank = _rank_or_error(profile.grade, GRADE_RANK, "profile grade")
    grade_score = (
        1.0
        if profile_rank >= minimum_rank
        else 0.5
        if profile_rank == minimum_rank - 1
        else 0.0
    )

    normalized_position = _normalize_text(profile.position)
    position_score = (
        1.0
        if any(
            normalized_position == _normalize_text(position)
            for position in requirement.seniority.positions
        )
        else 0.0
    )
    seniority_score = grade_score * 0.7 + position_score * 0.3

    if not requirement.expected_project_roles:
        raise ValueError("expected_project_roles must not be empty")
    expected_roles = {
        _normalize_text(role) for role in requirement.expected_project_roles
    }
    matched_roles = [
        experience.role
        for experience in profile.professional_experience
        if _normalize_text(experience.role) in expected_roles
    ]
    project_role_score = 1.0 if matched_roles else 0.0
    return (
        seniority_score * 0.5 + project_role_score * 0.5,
        "A profil grade- és pozícióegyezése alapján számított érték.",
        "A profil projekt-szerepei alapján számított érték.",
        matched_roles,
    )


def _score_languages(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
) -> tuple[float, list[str]]:
    if not requirement.language_requirements:
        raise ValueError("language_requirements must not be empty")

    profile_languages = {
        _normalize_text(language.language): language.level
        for language in profile.languages
    }
    required_scores: list[float] = []
    optional_scores: list[float] = []
    missing_required: list[str] = []
    for language_requirement in requirement.language_requirements:
        minimum_rank = _rank_or_error(
            language_requirement.minimum_level,
            LANGUAGE_LEVEL_RANK,
            "required language level",
        )
        profile_level = profile_languages.get(
            _normalize_text(language_requirement.language)
        )
        score = 0.0
        if profile_level is not None:
            profile_level_rank = _rank_or_error(
                profile_level,
                LANGUAGE_LEVEL_RANK,
                "profile language level",
            )
            score = 1.0 if profile_level_rank >= minimum_rank else 0.0
        if language_requirement.required:
            required_scores.append(score)
            if score == 0.0:
                missing_required.append(language_requirement.language)
        else:
            optional_scores.append(score)

    if required_scores and optional_scores:
        score = mean(required_scores) * 0.8 + mean(optional_scores) * 0.2
    elif required_scores:
        score = mean(required_scores)
    else:
        score = mean(optional_scores)
    return score, missing_required


def score_project_match(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
) -> ProjectMatchResult:
    skills_score, matched_required, missing_required = _score_skills(profile, requirement)
    matched_preferred = _match_preferred_skills(profile, requirement)
    industry_score, matched_industries = _score_industry(profile, requirement)
    seniority_role_score, seniority_explanation, role_explanation, matched_roles = (
        _score_seniority_and_role(profile, requirement)
    )
    language_score, missing_required_languages = _score_languages(profile, requirement)

    weights = requirement.weights
    weighted_scores = {
        "kötelező_kompetenciák": skills_score * weights.mandatory_skills,
        "iparági_tapasztalat": industry_score * weights.industry_experience,
        "senioritás_projektszerep": seniority_role_score * weights.seniority_project_role,
        "nyelvtudás": language_score * weights.language_knowledge,
    }
    total_score = sum(weighted_scores.values())

    status = (
        "strong_match"
        if total_score >= 0.75 and not missing_required and not missing_required_languages
        else "partial_match"
        if total_score >= 0.50
        else "significant_gap"
    )
    warnings = [
        *(f"Hiányzó kötelező kompetencia: {skill}" for skill in missing_required),
        *(
            ["A profil nem rendelkezik a megadott iparági tapasztalattal."]
            if requirement.industries and not matched_industries
            else []
        ),
        *(
            f"A profil nem teljesíti a kötelező nyelvi követelményt: {language}"
            for language in missing_required_languages
        ),
    ]
    breakdown = {
        "kötelező_kompetenciák": ScoreComponent(
            raw_score=skills_score,
            weight=weights.mandatory_skills,
            weighted_score=weighted_scores["kötelező_kompetenciák"],
            explanation=(
                f"A profil a {len(requirement.mandatory_skills)} kötelező kompetenciából "
                f"{len(matched_required)}-mal rendelkezik."
            ),
        ),
        "iparági_tapasztalat": ScoreComponent(
            raw_score=industry_score,
            weight=weights.industry_experience,
            weighted_score=weighted_scores["iparági_tapasztalat"],
            explanation=(
                "A profil rendelkezik a megadott iparági tapasztalatok egyikével."
                if matched_industries or not requirement.industries
                else "A profil nem rendelkezik a megadott iparági tapasztalattal."
            ),
        ),
        "senioritás_projektszerep": ScoreComponent(
            raw_score=seniority_role_score,
            weight=weights.seniority_project_role,
            weighted_score=weighted_scores["senioritás_projektszerep"],
            explanation=f"{seniority_explanation} {role_explanation}",
        ),
        "nyelvtudás": ScoreComponent(
            raw_score=language_score,
            weight=weights.language_knowledge,
            weighted_score=weighted_scores["nyelvtudás"],
            explanation=(
                "A profil teljesíti a nyelvi követelményeket."
                if not missing_required_languages
                else "A profil nem teljesíti az összes kötelező nyelvi követelményt."
            ),
        ),
    }
    return ProjectMatchResult(
        profile_id=profile.id,
        profile_name=profile.name,
        requirement_id=requirement.id,
        total_score=total_score,
        status=status,
        skills_score=skills_score,
        industry_score=industry_score,
        seniority_role_score=seniority_role_score,
        language_score=language_score,
        score_breakdown=breakdown,
        matched_required_skills=matched_required,
        missing_required_skills=missing_required,
        matched_preferred_skills=matched_preferred,
        matched_industries=matched_industries,
        matched_project_roles=matched_roles,
        missing_required_languages=missing_required_languages,
        warnings=warnings,
    )


def rank_project_matches(
    profiles: list[ConsultantProfile],
    requirement: ProjectRequirement,
    limit: int | None = None,
) -> list[ProjectMatchResult]:
    if limit is not None and limit < 0:
        raise ValueError("limit must be non-negative")
    if limit == 0:
        return []

    results = [score_project_match(profile, requirement) for profile in profiles]
    results.sort(
        key=lambda result: (
            -result.total_score,
            -result.skills_score,
            -result.seniority_role_score,
            -len(result.matched_preferred_skills),
            result.profile_id,
        )
    )
    return results if limit is None else results[:limit]
