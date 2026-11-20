from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from matching.models import ConsultantProfile, MentorTopicResult, MentoringRequest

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
