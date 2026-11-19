from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from statistics import mean

from matching.models import (
    ConsultantProfile,
    LanguageRequirement,
    ProjectMatchResult,
    ProjectRequirement,
    ScoreComponent,
)


GRADE_RANK = {
    "J1": 1,
    "J2": 2,
    "T1": 3,
    "T2": 4,
    "T3": 5,
    "V1": 6,
    "V2": 7,
    "V3": 8,
    "PR": 9,
    "PA": 10,
}

LANGUAGE_LEVEL_RANK = {
    "A1": 1,
    "A2": 2,
    "B1": 3,
    "B2": 4,
    "C1": 5,
    "C2": 6,
}


@dataclass(frozen=True)
class _SeniorityRoleScores:
    grade_score: float
    position_score: float
    seniority_score: float
    project_role_score: float
    seniority_role_score: float
    grade_meets_minimum: bool
    position_matches: bool
    grade_rank_difference: int
    matched_project_roles: list[str]


@dataclass(frozen=True)
class _LanguageRequirementScore:
    language: str
    minimum_level: str
    matched_profile_level: str | None
    partial_score: float
    required: bool
    satisfied: bool
    missing: bool
    below_required_level: bool


@dataclass(frozen=True)
class _LanguageScores:
    language_score: float
    requirement_scores: list[_LanguageRequirementScore]
    missing_required_languages: list[str]

    def __iter__(self) -> Iterator[float | list[str]]:
        yield self.language_score
        yield self.missing_required_languages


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
    normalized = _normalize_text(value).upper()
    try:
        return ranking[normalized]
    except KeyError as exc:
        raise ValueError(f"unknown {description}: {value}") from exc


def _grade_rank_or_error(value: str, source: str) -> int:
    normalized = _normalize_text(value).upper()
    try:
        return GRADE_RANK[normalized]
    except KeyError as exc:
        raise ValueError(f"unknown {source} grade: {value}") from exc


def _score_grade(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
) -> tuple[float, bool, int]:
    minimum_rank = _grade_rank_or_error(
        requirement.seniority.minimum_grade,
        "minimum grade from requirement",
    )
    profile_rank = _grade_rank_or_error(profile.grade, "profile")
    grade_rank_difference = profile_rank - minimum_rank
    grade_meets_minimum = grade_rank_difference >= 0
    grade_score = (
        1.0
        if grade_meets_minimum
        else 0.5
        if grade_rank_difference == -1
        else 0.0
    )
    return grade_score, grade_meets_minimum, grade_rank_difference


def _score_position(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
) -> tuple[float, bool]:
    if not requirement.seniority.positions:
        raise ValueError("accepted seniority positions cannot be empty")
    normalized_position = _normalize_text(profile.position)
    position_matches = any(
        normalized_position == _normalize_text(position)
        for position in requirement.seniority.positions
    )
    return (1.0 if position_matches else 0.0), position_matches


def _score_project_role(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
) -> tuple[float, list[str]]:
    if not requirement.expected_project_roles:
        raise ValueError("expected_project_roles; project roles cannot be empty")
    expected_roles = {
        _normalize_text(role) for role in requirement.expected_project_roles
    }
    matched_normalized: set[str] = set()
    matched_roles: list[str] = []
    for experience in profile.professional_experience:
        normalized_role = _normalize_text(experience.role)
        if normalized_role in expected_roles and normalized_role not in matched_normalized:
            matched_roles.append(experience.role)
            matched_normalized.add(normalized_role)
    return (1.0 if matched_roles else 0.0), matched_roles


def _score_seniority_and_role(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
) -> _SeniorityRoleScores:
    grade_score, grade_meets_minimum, grade_rank_difference = _score_grade(
        profile,
        requirement,
    )
    position_score, position_matches = _score_position(profile, requirement)
    seniority_score = grade_score * 0.7 + position_score * 0.3
    project_role_score, matched_project_roles = _score_project_role(
        profile,
        requirement,
    )
    return _SeniorityRoleScores(
        grade_score=grade_score,
        position_score=position_score,
        seniority_score=seniority_score,
        project_role_score=project_role_score,
        seniority_role_score=seniority_score * 0.5 + project_role_score * 0.5,
        grade_meets_minimum=grade_meets_minimum,
        position_matches=position_matches,
        grade_rank_difference=grade_rank_difference,
        matched_project_roles=matched_project_roles,
    )


def _profile_language_levels(profile: ConsultantProfile) -> dict[str, str]:
    profile_languages: dict[str, str] = {}
    for language in profile.languages:
        normalized_language = _normalize_text(language.language)
        if normalized_language in profile_languages:
            raise ValueError(
                f"profile {profile.id} contains duplicate normalized profile language: "
                f"{normalized_language}"
            )
        _rank_or_error(
            language.level,
            LANGUAGE_LEVEL_RANK,
            "profile language level",
        )
        profile_languages[normalized_language] = language.level
    return profile_languages


def _score_language_requirement(
    profile: ConsultantProfile,
    language_requirement: LanguageRequirement,
) -> _LanguageRequirementScore:
    profile_languages = _profile_language_levels(profile)
    minimum_rank = _rank_or_error(
        language_requirement.minimum_level,
        LANGUAGE_LEVEL_RANK,
        "required language level from requirement",
    )
    profile_level = profile_languages.get(
        _normalize_text(language_requirement.language)
    )
    below_required_level = False
    if profile_level is None:
        score = 0.0
    else:
        profile_level_rank = _rank_or_error(
            profile_level,
            LANGUAGE_LEVEL_RANK,
            "profile language level",
        )
        below_required_level = profile_level_rank < minimum_rank
        score = 1.0 if not below_required_level else 0.0
    return _LanguageRequirementScore(
        language=language_requirement.language,
        minimum_level=language_requirement.minimum_level,
        matched_profile_level=profile_level,
        partial_score=score,
        required=language_requirement.required,
        satisfied=score == 1.0,
        missing=profile_level is None,
        below_required_level=below_required_level,
    )


def _score_languages(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
) -> _LanguageScores:
    if not requirement.language_requirements:
        raise ValueError("language_requirements must not be empty")

    _profile_language_levels(profile)

    required_scores: list[float] = []
    optional_scores: list[float] = []
    missing_required: list[str] = []
    requirement_scores: list[_LanguageRequirementScore] = []
    for language_requirement in requirement.language_requirements:
        language_score_details = _score_language_requirement(
            profile,
            language_requirement,
        )
        requirement_scores.append(language_score_details)
        if language_requirement.required:
            required_scores.append(language_score_details.partial_score)
            if not language_score_details.satisfied:
                missing_required.append(language_requirement.language)
        else:
            optional_scores.append(language_score_details.partial_score)

    if required_scores and optional_scores:
        score = mean(required_scores) * 0.8 + mean(optional_scores) * 0.2
    elif required_scores:
        score = mean(required_scores)
    else:
        score = mean(optional_scores)
    return _LanguageScores(
        language_score=score,
        requirement_scores=requirement_scores,
        missing_required_languages=missing_required,
    )


def score_project_match(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
) -> ProjectMatchResult:
    skills_score, matched_required, missing_required = _score_skills(profile, requirement)
    matched_preferred = _match_preferred_skills(profile, requirement)
    industry_score, matched_industries = _score_industry(profile, requirement)
    seniority_role_details = _score_seniority_and_role(profile, requirement)
    seniority_role_score = seniority_role_details.seniority_role_score
    matched_roles = seniority_role_details.matched_project_roles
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
            explanation=(
                "A profil grade- és pozícióegyezése, valamint projekt-szerepei "
                "alapján számított érték."
            ),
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
