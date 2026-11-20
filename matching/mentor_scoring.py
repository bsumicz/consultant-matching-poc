from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from matching.models import (
    ConsultantProfile,
    MentorFrequencyResult,
    MentorLanguageResult,
    MentorTopicResult,
    MentoringRequest,
)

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

    topic_results: list[MentorTopicResult] = []
    matched_topics: list[str] = []
    missing_topics: list[str] = []
    below_minimum_topics: list[str] = []

    for topic in request.topics:
        normalized_topic = _normalize_text(topic)
        skill_level = profile_skills.get(normalized_topic)
        if skill_level is None:
            topic_results.append(
                MentorTopicResult(
                    topic=topic,
                    profile_skill_level=None,
                    partial_score=0.0,
                    minimum_required_level=request.minimum_competence_level,
                    matched=False,
                    minimum_satisfied=False,
                )
            )
            missing_topics.append(topic)
            continue

        minimum_satisfied = (
            request.minimum_competence_level is None
            or skill_level >= request.minimum_competence_level
        )
        topic_results.append(
            MentorTopicResult(
                topic=topic,
                profile_skill_level=skill_level,
                partial_score=skill_level / 5.0,
                minimum_required_level=request.minimum_competence_level,
                matched=True,
                minimum_satisfied=minimum_satisfied,
            )
        )
        matched_topics.append(topic)
        if not minimum_satisfied:
            below_minimum_topics.append(topic)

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
            profile_level = profile_languages.get(_normalize_text(language))
            if profile_level is None:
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

            profile_level = profile_languages.get(
                _normalize_text(requirement.language)
            )
            if profile_level is None:
                language_results.append(
                    MentorLanguageResult(
                        language=requirement.language,
                        minimum_required_level=requirement.minimum_level,
                        profile_level=None,
                        partial_score=0.0,
                        matched=False,
                        minimum_satisfied=False,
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
