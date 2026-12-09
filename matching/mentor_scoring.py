from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from matching.models import (
    ConsultantProfile,
    MentorDomainPreferenceResult,
    MentorFrequencyResult,
    MentorLanguageResult,
    MentorMatchResult,
    MentorTopicResult,
    MentoringRequest,
    ScoreComponent,
    TOOL_TOPIC_PARTIAL_SCORE,
)

DEFAULT_MENTOR_LANGUAGE: Final = "magyar"

FREQUENCY_RANK: Final[Mapping[str, int]] = MappingProxyType(
    {
        "negyedévente": 1,
        "havonta": 2,
        "kéthetente": 3,
        "hetente": 4,
    }
)

LANGUAGE_LEVEL_RANK: Final[Mapping[str, int]] = MappingProxyType(
    {
        "A1": 1,
        "A2": 2,
        "B1": 3,
        "B2": 4,
        "C1": 5,
        "C2": 6,
    }
)


def _normalize_text(value: str) -> str:
    return " ".join(value.strip().casefold().split())


@dataclass(frozen=True)
class _MentorTopicScores:
    score: float
    topic_results: list[MentorTopicResult]
    matched_topics: list[str]
    missing_topics: list[str]
    below_minimum_topics: list[str]
    satisfied_topic_count: int


@dataclass(frozen=True)
class _MentorLanguageScores:
    score: float
    language_results: list[MentorLanguageResult]
    missing_languages: list[str]


def filter_mentor_candidates(
    profiles: list[ConsultantProfile],
    request: MentoringRequest,
) -> list[ConsultantProfile]:
    if not request.mentor_availability_required:
        return list(profiles)
    return [profile for profile in profiles if profile.mentor_available]


def _score_topics(
    profile: ConsultantProfile,
    request: MentoringRequest,
) -> _MentorTopicScores:
    if not request.topics:
        raise ValueError(f"request {request.id} must contain at least one topic")

    profile_skills: dict[str, int] = {}
    for skill in profile.skills:
        normalized_skill = _normalize_text(skill.name)
        if normalized_skill in profile_skills:
            raise ValueError(
                f"duplicate normalized profile skill '{normalized_skill}' "
                f"for profile {profile.id}"
            )
        profile_skills[normalized_skill] = skill.level

    normalized_topics: set[str] = set()
    for topic in request.topics:
        normalized_topic = _normalize_text(topic)
        if normalized_topic in normalized_topics:
            raise ValueError(
                f"duplicate normalized request topic '{normalized_topic}' "
                f"for request {request.id}"
            )
        normalized_topics.add(normalized_topic)

    profile_tools = {_normalize_text(tool) for tool in profile.tools}
    topic_results: list[MentorTopicResult] = []
    matched_topics: list[str] = []
    missing_topics: list[str] = []
    below_minimum_topics: list[str] = []

    for topic in request.topics:
        normalized_topic = _normalize_text(topic)
        skill_level = profile_skills.get(normalized_topic)
        tool_only = skill_level is None and normalized_topic in profile_tools
        matched = skill_level is not None or tool_only
        minimum_satisfied = matched and (
            request.minimum_competence_level is None
            or (skill_level is not None and skill_level >= request.minimum_competence_level)
        )
        partial_score = skill_level / 5.0 if skill_level is not None else (
            TOOL_TOPIC_PARTIAL_SCORE if tool_only else 0.0
        )
        topic_results.append(
            MentorTopicResult(
                topic=topic,
                profile_skill_level=skill_level,
                partial_score=partial_score,
                minimum_required_level=request.minimum_competence_level,
                matched=matched,
                minimum_satisfied=minimum_satisfied,
                tool_only=tool_only,
            )
        )
        if matched:
            matched_topics.append(topic)
            if not minimum_satisfied:
                below_minimum_topics.append(topic)
        else:
            missing_topics.append(topic)

    score = sum(result.partial_score for result in topic_results) / len(topic_results)
    return _MentorTopicScores(
        score=score,
        topic_results=topic_results,
        matched_topics=matched_topics,
        missing_topics=missing_topics,
        below_minimum_topics=below_minimum_topics,
        satisfied_topic_count=sum(
            result.minimum_satisfied for result in topic_results
        ),
    )


def _score_languages(
    profile: ConsultantProfile,
    request: MentoringRequest,
) -> _MentorLanguageScores:
    profile_languages: dict[str, str] = {}
    for language in profile.languages:
        normalized_language = _normalize_text(language.language)
        if normalized_language in profile_languages:
            raise ValueError(
                f"duplicate normalized profile language '{normalized_language}' "
                f"for profile {profile.id}"
            )
        profile_languages[normalized_language] = language.level

    if request.languages is not None:
        requested_languages = request.languages
        normalized_requested: set[str] = set()
        for language in requested_languages:
            normalized_language = _normalize_text(language)
            if normalized_language in normalized_requested:
                raise ValueError(
                    f"duplicate normalized request language '{normalized_language}' "
                    f"for request {request.id}"
                )
            normalized_requested.add(normalized_language)

        if not requested_languages:
            raise ValueError(
                f"request {request.id} must contain at least one active language"
            )

        language_results: list[MentorLanguageResult] = []
        missing_languages: list[str] = []
        for language in requested_languages:
            normalized_language = _normalize_text(language)
            profile_level = profile_languages.get(normalized_language)
            implicit_default = profile_level is None and normalized_language == DEFAULT_MENTOR_LANGUAGE
            if profile_level is None and not implicit_default:
                language_results.append(
                    MentorLanguageResult(
                        language=language,
                        minimum_required_level=None,
                        profile_level=None,
                        partial_score=0.0,
                        matched=False,
                        minimum_satisfied=False,
                    )
                )
                missing_languages.append(language)
                continue

            language_results.append(
                MentorLanguageResult(
                    language=language,
                    minimum_required_level=None,
                    profile_level=profile_level,
                    partial_score=1.0,
                    matched=True,
                    minimum_satisfied=True,
                    implicit_default=implicit_default,
                )
            )
    else:
        requested_requirements = request.language_requirements
        if not requested_requirements:
            raise ValueError(
                f"request {request.id} must contain at least one active language"
            )

        normalized_requested = set()
        for requirement in requested_requirements:
            normalized_language = _normalize_text(requirement.language)
            if normalized_language in normalized_requested:
                raise ValueError(
                    f"duplicate normalized request language '{normalized_language}' "
                    f"for request {request.id}"
                )
            normalized_requested.add(normalized_language)

        language_results = []
        missing_languages = []
        for requirement in requested_requirements:
            if requirement.minimum_level not in LANGUAGE_LEVEL_RANK:
                raise ValueError(
                    f"unknown requirement CEFR level '{requirement.minimum_level}' "
                    f"for request {request.id}"
                )

            normalized_language = _normalize_text(requirement.language)
            profile_level = profile_languages.get(normalized_language)
            if profile_level is None:
                implicit_default = normalized_language == DEFAULT_MENTOR_LANGUAGE
                language_results.append(
                    MentorLanguageResult(
                        language=requirement.language,
                        minimum_required_level=requirement.minimum_level,
                        profile_level=None,
                        partial_score=0.0,
                        matched=implicit_default,
                        minimum_satisfied=False,
                        implicit_default=implicit_default,
                    )
                )
                missing_languages.append(requirement.language)
                continue

            if profile_level not in LANGUAGE_LEVEL_RANK:
                raise ValueError(
                    f"unknown profile CEFR level '{profile_level}' "
                    f"for profile {profile.id}"
                )
            minimum_satisfied = (
                LANGUAGE_LEVEL_RANK[profile_level]
                >= LANGUAGE_LEVEL_RANK[requirement.minimum_level]
            )
            language_results.append(
                MentorLanguageResult(
                    language=requirement.language,
                    minimum_required_level=requirement.minimum_level,
                    profile_level=profile_level,
                    partial_score=1.0 if minimum_satisfied else 0.0,
                    matched=True,
                    minimum_satisfied=minimum_satisfied,
                )
            )
            if not minimum_satisfied:
                missing_languages.append(requirement.language)

    return _MentorLanguageScores(
        score=sum(result.partial_score for result in language_results)
        / len(language_results),
        language_results=language_results,
        missing_languages=missing_languages,
    )


def _score_frequency(
    profile: ConsultantProfile,
    request: MentoringRequest,
) -> MentorFrequencyResult:
    requested_frequency = request.frequency
    requested_rank = FREQUENCY_RANK.get(_normalize_text(requested_frequency))
    if requested_rank is None:
        raise ValueError(
            f"unknown request frequency '{requested_frequency}' "
            f"for request {request.id}"
        )

    profile_frequency = profile.mentoring_frequency
    if profile_frequency is None:
        return MentorFrequencyResult(
            requested_frequency=requested_frequency,
            profile_frequency=None,
            rank_difference=None,
            score=0.0,
            satisfied=False,
        )

    profile_rank = FREQUENCY_RANK.get(_normalize_text(profile_frequency))
    if profile_rank is None:
        raise ValueError(
            f"unknown profile frequency '{profile_frequency}' "
            f"for profile {profile.id}"
        )

    rank_difference = profile_rank - requested_rank
    if rank_difference >= 0:
        score = 1.0
        satisfied = True
    elif rank_difference == -1:
        score = 0.5
        satisfied = False
    else:
        score = 0.0
        satisfied = False

    return MentorFrequencyResult(
        requested_frequency=requested_frequency,
        profile_frequency=profile_frequency,
        rank_difference=rank_difference,
        score=score,
        satisfied=satisfied,
    )


def _score_domain_preference(
    profile: ConsultantProfile,
    request: MentoringRequest,
) -> MentorDomainPreferenceResult:
    normalized_preferred_centers: set[str] = set()
    for center in request.preferred_competence_centers:
        normalized_center = _normalize_text(center)
        if normalized_center in normalized_preferred_centers:
            raise ValueError(
                f"duplicate normalized request preferred_competence_centers "
                f"'{normalized_center}' for request {request.id}"
            )
        normalized_preferred_centers.add(normalized_center)

    normalized_industry_preferences: set[str] = set()
    for industry in request.industry_preferences:
        normalized_industry = _normalize_text(industry)
        if normalized_industry in normalized_industry_preferences:
            raise ValueError(
                f"duplicate normalized request industry_preferences "
                f"'{normalized_industry}' for request {request.id}"
            )
        normalized_industry_preferences.add(normalized_industry)

    normalized_profile_industries: set[str] = set()
    for industry in profile.industry_experience:
        normalized_industry = _normalize_text(industry)
        if normalized_industry in normalized_profile_industries:
            raise ValueError(
                f"duplicate normalized profile industry_experience "
                f"'{normalized_industry}' for profile {profile.id}"
            )
        normalized_profile_industries.add(normalized_industry)

    competence_center_applicable = bool(normalized_preferred_centers)
    matched_competence_centers = (
        [
            center
            for center in request.preferred_competence_centers
            if _normalize_text(center)
            == _normalize_text(profile.competence_center)
        ]
        if competence_center_applicable
        else []
    )
    competence_center_score = (
        1.0 if matched_competence_centers else 0.0
        if competence_center_applicable
        else None
    )

    industry_applicable = bool(normalized_industry_preferences)
    matched_industries = (
        [
            industry
            for industry in profile.industry_experience
            if _normalize_text(industry) in normalized_industry_preferences
        ]
        if industry_applicable
        else []
    )
    industry_score = (
        1.0 if matched_industries else 0.0
        if industry_applicable
        else None
    )

    if not competence_center_applicable and not industry_applicable:
        domain_preference_score = 1.0
    elif competence_center_applicable and not industry_applicable:
        domain_preference_score = competence_center_score
    elif not competence_center_applicable and industry_applicable:
        domain_preference_score = industry_score
    else:
        domain_preference_score = (
            competence_center_score * 0.60 + industry_score * 0.40
        )

    return MentorDomainPreferenceResult(
        competence_center_applicable=competence_center_applicable,
        competence_center_score=competence_center_score,
        industry_applicable=industry_applicable,
        industry_score=industry_score,
        domain_preference_score=domain_preference_score,
        matched_competence_centers=matched_competence_centers,
        matched_industries=matched_industries,
        domain_preference_text=request.domain_preference,
    )


def score_mentor_match(
    profile: ConsultantProfile,
    request: MentoringRequest,
) -> MentorMatchResult:
    if request.mentor_availability_required and not profile.mentor_available:
        raise ValueError(
            f"profile {profile.id} is unavailable for required mentor request {request.id}"
        )

    topic_scores = _score_topics(profile, request)
    language_scores = _score_languages(profile, request)
    frequency_result = _score_frequency(profile, request)
    domain_result = _score_domain_preference(profile, request)
    weights = request.weights

    weighted_scores = {
        "téma_kompetencia": topic_scores.score * weights.topic_competence,
        "nyelv": language_scores.score * weights.language,
        "gyakoriság": frequency_result.score * weights.frequency,
        "szakterületi_preferencia": (
            domain_result.domain_preference_score * weights.domain_preference
        ),
    }
    total_score = sum(weighted_scores.values())

    strong_match = (
        total_score >= 0.75
        and not topic_scores.missing_topics
        and not topic_scores.below_minimum_topics
        and not language_scores.missing_languages
    )
    status = (
        "strong_match"
        if strong_match
        else "partial_match"
        if total_score >= 0.50
        else "significant_gap"
    )

    topic_explanation = (
        f"A mentor a {len(topic_scores.topic_results)} igényelt témából "
        f"{len(topic_scores.matched_topics)} témához rendelkezik rögzített kompetenciával vagy eszközzel."
    )
    tool_topics = [item.topic for item in topic_scores.topic_results if item.tool_only]
    if tool_topics:
        topic_explanation += (
            f" A profil ezeket a témákat eszközként sorolja fel ({', '.join(tool_topics)}). "
            f"Az eszközegyezés témánként {TOOL_TOPIC_PARTIAL_SCORE:.0%} részpontot ér. "
            "A profilban ezekhez nincs rögzített kompetenciaszint."
        )
    if (
        request.minimum_competence_level is not None
        and topic_scores.matched_topics
        and not topic_scores.below_minimum_topics
    ):
        topic_explanation += (
            " A mentor minden megtalált témában eléri a minimum kompetenciaszintet."
        )

    language_explanation = (
        "A mentor teljesíti a megadott nyelvi feltételeket."
        if not language_scores.missing_languages
        else "A mentor nem teljesít minden nyelvi feltételt."
    )
    for item in language_scores.language_results:
        if item.implicit_default:
            language_explanation += (
                " A magyar alapértelmezett nyelv."
                if item.minimum_satisfied
                else " A magyar alapértelmezett nyelv, a kért szinthez rögzített nyelvi szint szükséges."
            )

    if frequency_result.profile_frequency is None:
        frequency_explanation = "A mentor gyakorisági elérhetősége nincs megadva."
    elif frequency_result.rank_difference is not None and frequency_result.rank_difference >= 0:
        frequency_explanation = (
            "A mentor a kért gyakorisággal vagy annál gyakrabban elérhető."
        )
    elif frequency_result.rank_difference == -1:
        frequency_explanation = (
            "A mentor a kért gyakoriságnál egy fokozattal ritkábban elérhető."
        )
    else:
        frequency_explanation = (
            "A mentor a kért gyakoriságnál jelentősen ritkábban elérhető."
        )

    if not domain_result.competence_center_applicable and not domain_result.industry_applicable:
        domain_explanation = "Az igény nem tartalmaz strukturált szakterületi preferenciát."
    elif domain_result.domain_preference_score == 1.0:
        domain_explanation = "A mentor teljesíti a strukturált szakterületi preferenciákat."
    else:
        cc_explanation = (
            "A mentor kompetenciaközpontja megfelel a preferenciának."
            if domain_result.competence_center_score == 1.0
            else "A mentor kompetenciaközpontja nem felel meg a preferenciának."
        ) if domain_result.competence_center_applicable else ""
        industry_explanation = (
            "A mentor rendelkezik a preferált iparági tapasztalattal."
            if domain_result.industry_score == 1.0
            else "A mentor nem rendelkezik a preferált iparági tapasztalattal."
        ) if domain_result.industry_applicable else ""
        domain_explanation = " ".join(
            part for part in (cc_explanation, industry_explanation) if part
        )

    warnings: list[str] = []

    def add_warning(value: str) -> None:
        if value not in warnings:
            warnings.append(value)

    if not request.mentor_availability_required and not profile.mentor_available:
        add_warning("A profil jelenleg nem jelzett mentorálási elérhetőséget.")
    for topic in topic_scores.missing_topics:
        add_warning(f"Hiányzó mentorálási téma: {topic}")
    for topic in topic_scores.below_minimum_topics:
        if topic in tool_topics:
            add_warning(
                f"A(z) {topic} eszközként szerepel. "
                f"A kért {request.minimum_competence_level}/5 szint nem igazolt."
            )
        else:
            add_warning(
                f"A(z) {topic} kompetenciaszintje nem éri el a "
                f"{request.minimum_competence_level}-as minimumot."
            )
    for language_result in language_scores.language_results:
        if language_result.minimum_satisfied:
            continue
        if language_result.implicit_default:
            add_warning(f"A magyar nyelv kért {language_result.minimum_required_level} szintje nincs rögzítve.")
        elif language_result.minimum_required_level is None:
            add_warning(
                f"A mentor nem teljesíti a(z) {language_result.language} "
                "nyelvi feltételt."
            )
        else:
            add_warning(
                f"A mentor nem teljesíti a(z) {language_result.language} "
                f"{language_result.minimum_required_level} nyelvi követelményt."
            )
    if frequency_result.score < 1.0:
        add_warning("A mentor a kért gyakoriságnál ritkábban elérhető.")
    if (
        domain_result.competence_center_applicable
        and not domain_result.matched_competence_centers
    ):
        add_warning(
            "A mentor kompetenciaközpontja nem szerepel a preferált központok között."
        )
    if domain_result.industry_applicable and not domain_result.matched_industries:
        add_warning("A mentor nem rendelkezik a preferált iparági tapasztalattal.")

    breakdown = {
        key: ScoreComponent(
            raw_score=raw_score,
            weight=weight,
            weighted_score=weighted_scores[key],
            explanation=explanation,
        )
        for key, raw_score, weight, explanation in (
            (
                "téma_kompetencia",
                topic_scores.score,
                weights.topic_competence,
                topic_explanation,
            ),
            ("nyelv", language_scores.score, weights.language, language_explanation),
            (
                "gyakoriság",
                frequency_result.score,
                weights.frequency,
                frequency_explanation,
            ),
            (
                "szakterületi_preferencia",
                domain_result.domain_preference_score,
                weights.domain_preference,
                domain_explanation,
            ),
        )
    }

    return MentorMatchResult(
        profile_id=profile.id,
        profile_name=profile.name,
        request_id=request.id,
        total_score=total_score,
        status=status,
        topic_competence_score=topic_scores.score,
        language_score=language_scores.score,
        frequency_score=frequency_result.score,
        domain_preference_score=domain_result.domain_preference_score,
        score_breakdown=breakdown,
        topic_results=topic_scores.topic_results,
        matched_topics=topic_scores.matched_topics,
        missing_topics=topic_scores.missing_topics,
        below_minimum_topics=topic_scores.below_minimum_topics,
        satisfied_topic_count=topic_scores.satisfied_topic_count,
        language_results=language_scores.language_results,
        missing_languages=language_scores.missing_languages,
        frequency_result=frequency_result,
        domain_preference_result=domain_result,
        warnings=warnings,
    )


def rank_mentor_matches(
    profiles: list[ConsultantProfile],
    request: MentoringRequest,
    limit: int | None = None,
) -> list[MentorMatchResult]:
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int)):
        raise TypeError("limit must be an integer or None")
    if limit is not None and limit < 0:
        raise ValueError("limit must be non-negative")
    if limit == 0:
        return []

    candidates = filter_mentor_candidates(profiles, request)
    results = [score_mentor_match(profile, request) for profile in candidates]
    results.sort(
        key=lambda result: (
            -result.total_score,
            -result.topic_competence_score,
            -result.satisfied_topic_count,
            -result.frequency_score,
            result.profile_id,
        )
    )
    return results if limit is None else results[:limit]
