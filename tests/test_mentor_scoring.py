from copy import deepcopy

import pytest

from matching.loader import load_all_data
from matching.mentor_scoring import FREQUENCY_RANK, LANGUAGE_LEVEL_RANK, _normalize_text
from matching.models import (
    MentorDomainPreferenceResult,
    MentorFrequencyResult,
    MentorLanguageResult,
    MentorMatchResult,
    MentorTopicResult,
    ScoreComponent,
)
from test_data_files import DATA_DIR


def topic_result(**overrides):
    values = {
        "topic": "adatvizualizáció",
        "profile_skill_level": 4,
        "partial_score": 0.8,
        "minimum_required_level": 3,
        "matched": True,
        "minimum_satisfied": True,
    }
    values.update(overrides)
    return MentorTopicResult(**values)


def language_result(**overrides):
    values = {
        "language": "angol",
        "minimum_required_level": "B2",
        "profile_level": "C1",
        "partial_score": 1.0,
        "matched": True,
        "minimum_satisfied": True,
    }
    values.update(overrides)
    return MentorLanguageResult(**values)


def frequency_result(**overrides):
    values = {
        "requested_frequency": "havonta",
        "profile_frequency": "hetente",
        "rank_difference": 2,
        "score": 1.0,
        "satisfied": True,
    }
    values.update(overrides)
    return MentorFrequencyResult(**values)


def domain_result(**overrides):
    values = {
        "competence_center_applicable": True,
        "competence_center_score": 1.0,
        "industry_applicable": True,
        "industry_score": 0.0,
        "domain_preference_score": 0.6,
        "matched_competence_centers": ["BI CC"],
        "matched_industries": [],
        "domain_preference_text": "Hasonló terület",
    }
    values.update(overrides)
    return MentorDomainPreferenceResult(**values)


def match_result(**overrides):
    breakdown = {
        "téma_kompetencia": ScoreComponent(
            raw_score=0.8, weight=0.55, weighted_score=0.44, explanation="téma"
        ),
        "nyelv": ScoreComponent(
            raw_score=1.0, weight=0.15, weighted_score=0.15, explanation="nyelv"
        ),
        "gyakoriság": ScoreComponent(
            raw_score=1.0, weight=0.15, weighted_score=0.15, explanation="gyakoriság"
        ),
        "szakterületi_preferencia": ScoreComponent(
            raw_score=0.6, weight=0.15, weighted_score=0.09, explanation="preferencia"
        ),
    }
    values = {
        "profile_id": "P-001",
        "profile_name": "Profil 001",
        "request_id": "MENTOR-001",
        "total_score": 0.83,
        "status": "strong_match",
        "topic_competence_score": 0.8,
        "language_score": 1.0,
        "frequency_score": 1.0,
        "domain_preference_score": 0.6,
        "score_breakdown": breakdown,
        "topic_results": [topic_result()],
        "matched_topics": ["adatvizualizáció"],
        "missing_topics": [],
        "below_minimum_topics": [],
        "satisfied_topic_count": 1,
        "language_results": [language_result()],
        "missing_languages": [],
        "frequency_result": frequency_result(),
        "domain_preference_result": domain_result(),
        "warnings": [],
    }
    values.update(overrides)
    return MentorMatchResult(**values)


def test_constants_and_normalization_are_exact():
    assert FREQUENCY_RANK == {
        "negyedévente": 1,
        "havonta": 2,
        "kéthetente": 3,
        "hetente": 4,
    }
    assert LANGUAGE_LEVEL_RANK == {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "C1": 5, "C2": 6}
    assert _normalize_text("  POWER   BI  ") == "power bi"
    assert _normalize_text("Power BI") != _normalize_text("PowerBI")


def test_rank_mappings_are_immutable():
    with pytest.raises(TypeError):
        FREQUENCY_RANK["havonta"] = 99
    with pytest.raises(TypeError):
        del FREQUENCY_RANK["havonta"]
    with pytest.raises(TypeError):
        LANGUAGE_LEVEL_RANK["C1"] = 99
    with pytest.raises(TypeError):
        del LANGUAGE_LEVEL_RANK["C1"]


def test_topic_result_validates_arithmetic_and_minimum():
    assert topic_result().partial_score == 0.8
    assert topic_result(profile_skill_level=4, partial_score=0.8000000005)
    with pytest.raises(ValueError, match="partial_score"):
        topic_result(partial_score=0.7)
    with pytest.raises(ValueError, match="minimum"):
        topic_result(minimum_satisfied=False)


@pytest.mark.parametrize(
    "overrides",
    [
        {"matched": False, "profile_skill_level": 4},
        {"matched": False, "partial_score": 0.1},
        {"matched": False, "minimum_satisfied": True},
        {"matched": True, "profile_skill_level": None},
        {"matched": True, "profile_skill_level": 4, "partial_score": 0.800001},
        {"topic": ""},
    ],
)
def test_topic_result_rejects_invalid_states(overrides):
    with pytest.raises(ValueError):
        topic_result(**overrides)


def test_language_result_validates_simple_and_structured_states():
    assert language_result(minimum_required_level=None, partial_score=1.0)
    assert language_result(matched=False, profile_level=None, partial_score=0.0, minimum_satisfied=False)
    assert language_result(minimum_required_level="B2", partial_score=0.0, minimum_satisfied=False)
    with pytest.raises(ValueError, match="partial_score"):
        language_result(partial_score=0.5)
    with pytest.raises(ValueError):
        language_result(matched=False, profile_level="B2")
    with pytest.raises(ValueError):
        language_result(language=" ")


def test_language_result_accepts_unknown_cefr_strings():
    assert language_result(profile_level="X1")
    assert language_result(
        minimum_required_level="X1",
        profile_level="X2",
        partial_score=1.0,
        minimum_satisfied=True,
    )


def test_frequency_result_validates_all_rank_bands_and_missing_profile():
    assert frequency_result(rank_difference=0, score=1.0, satisfied=True)
    assert frequency_result(rank_difference=-1, score=0.5, satisfied=False)
    assert frequency_result(rank_difference=-2, score=0.0, satisfied=False)
    assert frequency_result(profile_frequency=None, rank_difference=None, score=0.0, satisfied=False)
    with pytest.raises(ValueError):
        frequency_result(rank_difference=None)
    with pytest.raises(ValueError):
        frequency_result(rank_difference=-1, score=1.0)
    with pytest.raises(ValueError):
        frequency_result(requested_frequency=" ")


def test_frequency_result_accepts_unknown_source_names():
    assert frequency_result(
        requested_frequency="kétszer havonta",
        profile_frequency="rugalmas",
        rank_difference=2,
        score=1.0,
        satisfied=True,
    )


@pytest.mark.parametrize("score", [0.25, 0.75, -0.5, 1.5])
def test_frequency_result_rejects_invalid_scores(score):
    with pytest.raises(ValueError):
        frequency_result(score=score)


@pytest.mark.parametrize("minimum_required_level", [0, 6, "3", 3.0, True])
def test_topic_result_rejects_invalid_minimum_levels(minimum_required_level):
    with pytest.raises(ValueError):
        topic_result(minimum_required_level=minimum_required_level)


@pytest.mark.parametrize(
    "overrides",
    [
        {"competence_center_applicable": False, "competence_center_score": 0.0},
        {"industry_applicable": False, "matched_industries": ["autóipar"]},
        {"competence_center_applicable": True, "industry_applicable": False, "domain_preference_score": 0.0},
        {"competence_center_applicable": False, "industry_applicable": False, "domain_preference_score": 0.0},
        {"matched_competence_centers": ["BI CC", "BI CC"]},
        {"domain_preference_text": ""},
    ],
)
def test_domain_preference_result_rejects_inconsistent_states(overrides):
    with pytest.raises(ValueError):
        domain_result(**overrides)


def test_domain_preference_result_supports_each_applicability_combination():
    assert domain_result(
        competence_center_applicable=False,
        competence_center_score=None,
        matched_competence_centers=[],
        industry_applicable=False,
        industry_score=None,
        matched_industries=[],
        domain_preference_score=1.0,
    )
    assert domain_result(
        industry_applicable=False,
        industry_score=None,
        matched_industries=[],
        domain_preference_score=1.0,
    )
    assert domain_result(
        competence_center_applicable=False,
        competence_center_score=None,
        matched_competence_centers=[],
        domain_preference_score=0.0,
    )


def test_domain_preference_score_uses_tolerance_for_combined_score():
    assert domain_result(domain_preference_score=0.6 + 5e-10)
    with pytest.raises(ValueError, match="domain_preference_score"):
        domain_result(domain_preference_score=0.6 + 5e-9)


def test_matched_topic_below_minimum_is_valid():
    result = topic_result(
        profile_skill_level=2,
        partial_score=0.4,
        minimum_required_level=3,
        minimum_satisfied=False,
    )

    assert result.matched is True
    assert result.minimum_satisfied is False


def test_mentor_match_result_validates_exact_contract():
    result = match_result()
    assert isinstance(result, MentorMatchResult)
    assert set(result.score_breakdown) == {
        "téma_kompetencia",
        "nyelv",
        "gyakoriság",
        "szakterületi_preferencia",
    }


def test_missing_and_below_minimum_topics_are_distinguished():
    missing = topic_result(
        topic="hiányzó téma",
        profile_skill_level=None,
        partial_score=0.0,
        minimum_required_level=3,
        matched=False,
        minimum_satisfied=False,
    )
    below_minimum = topic_result(
        topic="alacsony téma",
        profile_skill_level=2,
        partial_score=0.4,
        minimum_required_level=3,
        matched=True,
        minimum_satisfied=False,
    )
    result = match_result(
        topic_results=[missing, below_minimum],
        matched_topics=["alacsony téma"],
        missing_topics=["hiányzó téma"],
        below_minimum_topics=["alacsony téma"],
        satisfied_topic_count=0,
    )

    assert result.missing_topics == ["hiányzó téma"]
    assert result.below_minimum_topics == ["alacsony téma"]
    assert "hiányzó téma" not in result.below_minimum_topics
    assert result.satisfied_topic_count == 0

    with pytest.raises(ValueError, match="below_minimum_topics"):
        match_result(
            topic_results=[missing, below_minimum],
            matched_topics=["alacsony téma"],
            missing_topics=["hiányzó téma"],
            below_minimum_topics=["hiányzó téma", "alacsony téma"],
            satisfied_topic_count=0,
        )


@pytest.mark.parametrize(
    "change",
    [
        {"score_breakdown": {"nyelv": ScoreComponent(raw_score=1.0, weight=0.15, weighted_score=0.15, explanation="nyelv")}},
        {"total_score": 0.82},
        {"topic_competence_score": 0.7},
        {"matched_topics": []},
        {"missing_topics": ["adatvizualizáció"]},
        {"below_minimum_topics": ["adatvizualizáció"]},
        {"satisfied_topic_count": 0},
        {"missing_languages": ["angol"]},
        {"frequency_score": 0.5},
        {"domain_preference_score": 1.0},
        {"warnings": ["duplicate", "duplicate"]},
    ],
)
def test_mentor_match_result_rejects_inconsistent_summaries(change):
    with pytest.raises((ValueError, TypeError)):
        match_result(**change)


def test_all_models_reject_extra_fields():
    with pytest.raises(ValueError):
        topic_result(extra_field=True)
    with pytest.raises(ValueError):
        language_result(extra_field=True)
    with pytest.raises(ValueError):
        frequency_result(extra_field=True)
    with pytest.raises(ValueError):
        domain_result(extra_field=True)
    with pytest.raises(ValueError):
        match_result(extra_field=True)


def test_current_data_still_loads():
    profiles, projects, mentoring_requests = load_all_data(DATA_DIR)
    assert len(profiles) == 50
    assert len(projects) == 8
    assert len(mentoring_requests) == 8
