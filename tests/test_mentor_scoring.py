from copy import deepcopy

import pytest

import matching.mentor_scoring as mentor_scoring
from matching.loader import load_all_data
from matching.mentor_scoring import (
    FREQUENCY_RANK,
    LANGUAGE_LEVEL_RANK,
    _normalize_text,
    _score_domain_preference,
    _score_frequency,
    _score_languages,
    _score_topics,
    filter_mentor_candidates,
    rank_mentor_matches,
    score_mentor_match,
)
from matching.models import (
    MentorDomainPreferenceResult,
    MentorFrequencyResult,
    MentorLanguageResult,
    MentorMatchResult,
    MentorTopicResult,
    ConsultantProfile,
    MentoringRequest,
    ScoreComponent,
)
from test_data_files import DATA_DIR


def make_profile(*, skills, profile_id="P-TEST", mentor_available=True):
    profiles, _, _ = load_all_data(DATA_DIR)
    data = deepcopy(profiles[0].model_dump(by_alias=True))
    data["id"] = profile_id
    data["készségek_és_kompetenciák"] = [
        {"megnevezés": name, "szint": level} for name, level in skills
    ]
    data["mentor_elérhető"] = "igen" if mentor_available else "nem"
    data["mentorálás_gyakorisága"] = "hetente" if mentor_available else ""
    return ConsultantProfile.model_validate(data)


def make_request(*, topics, minimum=None, availability_required=True, request_id="M-TEST"):
    _, _, requests = load_all_data(DATA_DIR)
    data = deepcopy(requests[0].model_dump(by_alias=True))
    data["id"] = request_id
    data["témák"] = topics
    data["minimum_kompetenciaszint"] = minimum
    data["mentor_elérhető_kötelező"] = availability_required
    return MentoringRequest.model_validate(data)


def make_language_profile(*, languages, profile_id="P-LANG"):
    profiles, _, _ = load_all_data(DATA_DIR)
    data = deepcopy(profiles[0].model_dump())
    data["id"] = profile_id
    data["languages"] = [
        {
            "language": name,
            "level": level,
            "certificate": "",
            "certificate_type": "",
        }
        for name, level in languages
    ]
    data["mentor_available"] = "igen"
    data["mentoring_frequency"] = "hetente"
    return ConsultantProfile.model_validate(data)


def make_language_request(
    *,
    languages=None,
    requirements=None,
    request_id="M-LANG",
):
    _, _, requests = load_all_data(DATA_DIR)
    data = deepcopy(requests[0].model_dump())
    data["id"] = request_id
    data["languages"] = languages
    data["language_requirements"] = (
        None
        if requirements is None
        else [
            {"language": name, "minimum_level": minimum, "required": True}
            for name, minimum in requirements
        ]
    )
    return MentoringRequest.model_validate(data)


def make_frequency_request(*, frequency, request_id="M-FREQ"):
    _, _, requests = load_all_data(DATA_DIR)
    data = deepcopy(requests[0].model_dump())
    data["id"] = request_id
    data["frequency"] = frequency
    return MentoringRequest.model_validate(data)


def test_power_bi_seed_recognizes_tools_and_implicit_hungarian():
    profiles, _, requests = load_all_data(DATA_DIR)
    profile = next(profile for profile in profiles if profile.id == "P044")
    request = next(request for request in requests if request.id == "MENTOR-001")
    result = score_mentor_match(profile, request)

    power_bi = next(item for item in result.topic_results if item.topic == "Power BI")
    assert power_bi.matched and power_bi.tool_only
    assert power_bi.profile_skill_level is None
    assert power_bi.partial_score == pytest.approx(0.2)
    assert not power_bi.minimum_satisfied
    assert "Power BI" not in result.missing_topics
    assert "Power BI" in result.below_minimum_topics
    assert any("Power BI eszközként szerepel" in warning for warning in result.warnings)
    assert "eszközként sorolja fel (Power BI)" in result.score_breakdown["téma_kompetencia"].explanation

    hungarian = next(item for item in result.language_results if item.language == "magyar")
    assert hungarian.implicit_default and hungarian.minimum_satisfied
    assert hungarian.profile_level is None
    assert result.missing_languages == []
    assert "alapértelmezett nyelv" in result.score_breakdown["nyelv"].explanation
    assert result.total_score == pytest.approx(0.8533333333333334)


def test_tool_only_topic_and_explicit_competency_are_not_counted_twice():
    profile = make_profile(skills=[]).model_copy(update={"tools": [" POWER  BI ", "Power BI"]})
    request = make_request(topics=["Power BI"])
    tool_only = score_mentor_match(profile, request).topic_results[0]
    assert tool_only.minimum_satisfied and tool_only.profile_skill_level is None
    assert tool_only.partial_score == pytest.approx(0.2)
    with_skill = make_profile(skills=[("Power BI", 3)]).model_copy(update={"tools": profile.tools})
    recorded = score_mentor_match(with_skill, request).topic_results[0]
    assert not recorded.tool_only
    assert recorded.profile_skill_level == 3
    assert recorded.partial_score == pytest.approx(0.6)


@pytest.mark.parametrize("recorded_level, satisfied", [(None, False), ("B1", False), ("C1", True)])
def test_hungarian_minimum_requires_recorded_proficiency(recorded_level, satisfied):
    languages = [("angol", "B2")]
    if recorded_level:
        languages.append(("magyar", recorded_level))
    profile = make_language_profile(languages=languages)
    request = make_language_request(requirements=[(" MAGYAR ", "B2"), ("angol", "B2"), ("német", "A1")])
    result = score_mentor_match(profile, request)
    hungarian, english, german = result.language_results
    assert hungarian.matched and hungarian.minimum_satisfied is satisfied
    assert hungarian.implicit_default is (recorded_level is None)
    assert hungarian.profile_level == recorded_level
    assert english.minimum_satisfied and not german.matched
    assert result.language_score == pytest.approx((1 + int(satisfied)) / 3)
    assert (" MAGYAR " in result.missing_languages) is not satisfied
    assert any("szintje nincs rögzítve" in item for item in result.warnings) is (recorded_level is None)


def make_domain_profile(
    *, competence_center="BI CC", industries=None, profile_id="P-DOMAIN"
):
    profiles, _, _ = load_all_data(DATA_DIR)
    data = deepcopy(profiles[0].model_dump())
    data["id"] = profile_id
    data["competence_center"] = competence_center
    data["industry_experience"] = list(industries or [])
    data["mentor_available"] = "igen"
    data["mentoring_frequency"] = "hetente"
    return ConsultantProfile.model_validate(data)


def make_domain_request(
    *,
    centers=None,
    industries=None,
    domain_preference="Hasonló terület",
    request_id="M-DOMAIN",
):
    _, _, requests = load_all_data(DATA_DIR)
    data = deepcopy(requests[0].model_dump())
    data["id"] = request_id
    data["preferred_competence_centers"] = list(centers or [])
    data["industry_preferences"] = list(industries or [])
    data["domain_preference"] = domain_preference
    return MentoringRequest.model_validate(data)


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


def make_match_profile(
    *,
    skills=(('adatvizualizáció', 5),),
    languages=(('angol', 'C1'),),
    mentor_available=True,
    frequency='hetente',
    competence_center='BI CC',
    industries=('autóipar',),
    profile_id='P-MATCH',
):
    profiles, _, _ = load_all_data(DATA_DIR)
    data = deepcopy(profiles[0].model_dump())
    data.update(
        {
            'id': profile_id,
            'skills': [
                {'name': name, 'level': level} for name, level in skills
            ],
            'languages': [
                {
                    'language': name,
                    'level': level,
                    'certificate': '',
                    'certificate_type': '',
                }
                for name, level in languages
            ],
            'mentor_available': 'igen' if mentor_available else 'nem',
            'mentoring_frequency': frequency if mentor_available else '',
            'competence_center': competence_center,
            'industry_experience': list(industries),
        }
    )
    return ConsultantProfile.model_validate(data)


def make_match_request(
    *,
    topics=('adatvizualizáció',),
    minimum=None,
    languages=('angol',),
    frequency='havonta',
    centers=(),
    industries=(),
    availability_required=False,
    weights=(0.55, 0.15, 0.15, 0.15),
    request_id='M-MATCH',
):
    _, _, requests = load_all_data(DATA_DIR)
    data = deepcopy(requests[0].model_dump())
    data.update(
        {
            'id': request_id,
            'topics': list(topics),
            'minimum_competence_level': minimum,
            'mentor_availability_required': availability_required,
            'languages': list(languages) if languages is not None else None,
            'language_requirements': None,
            'frequency': frequency,
            'preferred_competence_centers': list(centers),
            'industry_preferences': list(industries),
            'weights': {
                'topic_competence': weights[0],
                'language': weights[1],
                'frequency': weights[2],
                'domain_preference': weights[3],
            },
        }
    )
    return MentoringRequest.model_validate(data)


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


def test_score_mentor_match_uses_request_weights_and_exact_breakdown_keys():
    profile = make_match_profile()
    request = make_match_request(weights=(0.4, 0.3, 0.2, 0.1))

    result = score_mentor_match(profile, request)

    assert set(result.score_breakdown) == {
        "téma_kompetencia",
        "nyelv",
        "gyakoriság",
        "szakterületi_preferencia",
    }
    assert result.score_breakdown["téma_kompetencia"].weighted_score == 0.4
    assert result.score_breakdown["nyelv"].weighted_score == 0.3
    assert result.score_breakdown["gyakoriság"].weighted_score == 0.2
    assert result.score_breakdown["szakterületi_preferencia"].weighted_score == 0.1
    assert result.total_score == 1.0
    assert all(component.explanation for component in result.score_breakdown.values())


def test_score_mentor_match_status_boundaries_and_required_gaps():
    request = make_match_request(
        topics=("adatvizualizáció",),
        languages=("angol",),
        weights=(1.0, 0.0, 0.0, 0.0),
    )
    full = score_mentor_match(make_match_profile(), request)
    assert full.status == "strong_match"

    partial = score_mentor_match(
        make_match_profile(skills=(("adatvizualizáció", 3),)), request
    )
    assert partial.total_score == 0.6
    assert partial.status == "partial_match"

    gap = score_mentor_match(
        make_match_profile(skills=(("adatvizualizáció", 2),)), request
    )
    assert gap.total_score == 0.4
    assert gap.status == "significant_gap"

    missing_topic = score_mentor_match(
        make_match_profile(),
        request.model_copy(update={"topics": ["adatvizualizáció", "python"]}),
    )
    assert missing_topic.status == "partial_match"
    assert missing_topic.missing_topics == ["python"]


def test_score_mentor_match_exact_status_boundaries():
    strong_request = make_match_request(
        frequency="hetente",
        weights=(0.5, 0.25, 0.25, 0.0),
    )
    strong_result = score_mentor_match(
        make_match_profile(frequency="havonta"), strong_request
    )

    assert strong_result.total_score == 0.75
    assert strong_result.status == "strong_match"
    assert strong_result.missing_topics == []
    assert strong_result.below_minimum_topics == []
    assert strong_result.missing_languages == []

    partial_request = make_match_request(
        weights=(0.5, 0.5, 0.0, 0.0),
    )
    partial_result = score_mentor_match(
        make_match_profile(languages=()), partial_request
    )

    assert partial_result.total_score == 0.50
    assert partial_result.status == "partial_match"


@pytest.mark.parametrize(
    ("profile_frequency", "requested_frequency", "expected"),
    [
        (
            "hetente",
            "havonta",
            "A mentor a kért gyakorisággal vagy annál gyakrabban elérhető.",
        ),
        (
            "havonta",
            "kéthetente",
            "A mentor a kért gyakoriságnál egy fokozattal ritkábban elérhető.",
        ),
        (
            "havonta",
            "hetente",
            "A mentor a kért gyakoriságnál jelentősen ritkábban elérhető.",
        ),
    ],
)
def test_score_mentor_match_frequency_explanation_branches(
    profile_frequency, requested_frequency, expected
):
    result = score_mentor_match(
        make_match_profile(frequency=profile_frequency),
        make_match_request(frequency=requested_frequency),
    )

    assert result.score_breakdown["gyakoriság"].explanation == expected


def test_score_mentor_match_missing_frequency_explanation():
    result = score_mentor_match(
        make_match_profile(mentor_available=False),
        make_match_request(),
    )

    assert (
        result.score_breakdown["gyakoriság"].explanation
        == "A mentor gyakorisági elérhetősége nincs megadva."
    )


@pytest.mark.parametrize(
    ("centers", "industries", "competence_center", "profile_industries", "expected"),
    [
        (
            (),
            (),
            "BI CC",
            ("autóipar",),
            "Az igény nem tartalmaz strukturált szakterületi preferenciát.",
        ),
        (
            ("BI CC",),
            ("autóipar",),
            "BI CC",
            ("autóipar",),
            "A mentor teljesíti a strukturált szakterületi preferenciákat.",
        ),
        (
            ("BI CC",),
            ("pénzügy",),
            "BI CC",
            ("autóipar",),
            "A mentor kompetenciaközpontja megfelel a preferenciának. "
            "A mentor nem rendelkezik a preferált iparági tapasztalattal.",
        ),
        (
            ("Other CC",),
            ("autóipar",),
            "BI CC",
            ("autóipar",),
            "A mentor kompetenciaközpontja nem felel meg a preferenciának. "
            "A mentor rendelkezik a preferált iparági tapasztalattal.",
        ),
        (
            ("Other CC",),
            ("pénzügy",),
            "BI CC",
            ("autóipar",),
            "A mentor kompetenciaközpontja nem felel meg a preferenciának. "
            "A mentor nem rendelkezik a preferált iparági tapasztalattal.",
        ),
    ],
)
def test_score_mentor_match_domain_explanation_branches(
    centers, industries, competence_center, profile_industries, expected
):
    result = score_mentor_match(
        make_match_profile(
            competence_center=competence_center,
            industries=profile_industries,
        ),
        make_match_request(centers=centers, industries=industries),
    )

    assert (
        result.score_breakdown["szakterületi_preferencia"].explanation
        == expected
    )


def test_score_mentor_match_warnings_are_unique_and_in_documented_order():
    profile = make_match_profile(
        skills=(),
        languages=(),
        mentor_available=False,
        frequency="havonta",
        competence_center="Other CC",
        industries=("other",),
    )
    request = make_match_request(
        topics=("missing",),
        languages=("angol",),
        frequency="hetente",
        centers=("BI CC",),
        industries=("autóipar",),
        weights=(0.4, 0.2, 0.2, 0.2),
    )

    result = score_mentor_match(profile, request)

    assert result.warnings == [
        "A profil jelenleg nem jelzett mentorálási elérhetőséget.",
        "Hiányzó mentorálási téma: missing",
        "A mentor nem teljesíti a(z) angol nyelvi feltételt.",
        "A mentor a kért gyakoriságnál ritkábban elérhető.",
        "A mentor kompetenciaközpontja nem szerepel a preferált központok között.",
        "A mentor nem rendelkezik a preferált iparági tapasztalattal.",
    ]
    assert len(result.warnings) == len(set(result.warnings))


def test_score_mentor_match_below_minimum_warning_and_partial_status():
    profile = make_match_profile(skills=(("adatvizualizáció", 2),))
    request = make_match_request(
        minimum=3,
        weights=(0.8, 0.1, 0.05, 0.05),
    )

    result = score_mentor_match(profile, request)

    assert result.below_minimum_topics == ["adatvizualizáció"]
    assert result.warnings == [
        "A(z) adatvizualizáció kompetenciaszintje nem éri el a 3-as minimumot."
    ]
    assert result.status == "partial_match"


def test_score_mentor_match_frequency_and_domain_mismatch_can_still_be_strong():
    profile = make_match_profile(
        frequency="havonta",
        competence_center="Other CC",
        industries=("other",),
    )
    request = make_match_request(
        frequency="hetente",
        centers=("BI CC",),
        industries=("autóipar",),
        weights=(0.8, 0.1, 0.05, 0.05),
    )

    result = score_mentor_match(profile, request)

    assert result.total_score == 0.9
    assert result.status == "strong_match"
    assert result.missing_topics == []
    assert result.missing_languages == []


def test_score_mentor_match_rejects_unavailable_required_mentor():
    profile = make_match_profile(mentor_available=False)
    request = make_match_request(availability_required=True)

    with pytest.raises(ValueError) as error:
        score_mentor_match(profile, request)

    assert profile.id in str(error.value)
    assert request.id in str(error.value)


def test_score_mentor_match_returns_fresh_deterministic_results_without_mutation():
    profile = make_match_profile()
    request = make_match_request()
    profile_before = profile.model_dump()
    request_before = request.model_dump()

    first = score_mentor_match(profile, request)
    second = score_mentor_match(profile, request)

    assert first == second
    assert first is not second
    assert first.score_breakdown is not second.score_breakdown
    assert first.topic_results is not second.topic_results
    assert first.warnings is not second.warnings
    assert profile.model_dump() == profile_before
    assert request.model_dump() == request_before


def test_score_mentor_match_current_filtered_data_is_valid_and_data_is_unchanged():
    profiles, _, requests = load_all_data(DATA_DIR)
    source_files = [
        DATA_DIR / "profiles.json",
        DATA_DIR / "project_requirements.json",
        DATA_DIR / "mentoring_requests.json",
    ]
    before = [path.read_bytes() for path in source_files]

    results = [
        score_mentor_match(profile, request)
        for request in requests
        for profile in filter_mentor_candidates(profiles, request)
    ]

    assert len(profiles) == 50
    assert len(requests) == 8
    assert len(results) == 200
    assert all(isinstance(result, MentorMatchResult) for result in results)
    assert all(0.0 <= result.total_score <= 1.0 for result in results)
    assert all(
        0.0 <= score <= 1.0
        for result in results
        for score in (
            result.topic_competence_score,
            result.language_score,
            result.frequency_score,
            result.domain_preference_score,
        )
    )
    assert [path.read_bytes() for path in source_files] == before


def test_rank_mentor_matches_uses_all_tie_breakers(monkeypatch):
    profiles = [
        make_match_profile(profile_id=profile_id)
        for profile_id in ["P-C", "P-A", "P-B", "P-D", "P-E"]
    ]
    request = make_match_request()
    values = {
        "P-C": (0.8, 0.7, 2, 0.5),
        "P-A": (0.8, 0.7, 2, 0.5),
        "P-B": (0.8, 0.7, 2, 0.6),
        "P-D": (0.8, 0.7, 1, 1.0),
        "P-E": (0.9, 0.1, 0, 0.0),
    }

    def fake_score(profile, _request):
        total, topic, satisfied, frequency = values[profile.id]
        return match_result().model_copy(
            update={
                "profile_id": profile.id,
                "total_score": total,
                "topic_competence_score": topic,
                "satisfied_topic_count": satisfied,
                "frequency_score": frequency,
            }
        )

    monkeypatch.setattr(mentor_scoring, "score_mentor_match", fake_score)

    ranked = rank_mentor_matches(profiles, request)

    assert [result.profile_id for result in ranked] == [
        "P-E",
        "P-B",
        "P-A",
        "P-C",
        "P-D",
    ]


def test_rank_mentor_matches_is_order_independent_and_returns_fresh_lists(monkeypatch):
    profiles = [
        make_match_profile(profile_id=profile_id)
        for profile_id in ["P-C", "P-A", "P-B"]
    ]
    request = make_match_request()

    def fake_score(profile, _request):
        return match_result(profile_id=profile.id).model_copy(
            update={
                "total_score": 0.8,
                "topic_competence_score": 0.8,
                "satisfied_topic_count": 1,
                "frequency_score": 1.0,
            }
        )

    monkeypatch.setattr(mentor_scoring, "score_mentor_match", fake_score)
    original_order = [profile.id for profile in profiles]

    first = rank_mentor_matches(profiles, request)
    second = rank_mentor_matches(list(reversed(profiles)), request)
    repeated = rank_mentor_matches(profiles, request)

    first_tuples = [_ranking_tuple(result) for result in first]
    assert first_tuples == [_ranking_tuple(result) for result in second]
    assert first == repeated
    assert first is not second
    assert first is not repeated
    assert [profile.id for profile in profiles] == original_order


@pytest.mark.parametrize(
    ("limit", "expected_count"),
    [(None, 3), (0, 0), (1, 1), (3, 3), (100, 3)],
)
def test_rank_mentor_matches_limit_handling(monkeypatch, limit, expected_count):
    profiles = [
        make_match_profile(profile_id=profile_id)
        for profile_id in ["P-1", "P-2", "P-3"]
    ]
    request = make_match_request()
    monkeypatch.setattr(
        mentor_scoring,
        "score_mentor_match",
        lambda profile, _request: match_result(profile_id=profile.id),
    )

    assert len(rank_mentor_matches(profiles, request, limit=limit)) == expected_count


@pytest.mark.parametrize("limit", [-1, -2])
def test_rank_mentor_matches_rejects_negative_limit(limit):
    with pytest.raises(ValueError):
        rank_mentor_matches([], make_match_request(), limit=limit)


@pytest.mark.parametrize("limit", [True, 1.5, "1", object()])
def test_rank_mentor_matches_rejects_invalid_limit_types(limit):
    with pytest.raises(TypeError):
        rank_mentor_matches([], make_match_request(), limit=limit)


def test_rank_mentor_matches_propagates_scoring_errors_without_partial_results():
    profiles = [
        make_match_profile(
            skills=(("adatvizualizáció", 5), (" ADATVIZUALIZÁCIÓ ", 4)),
            profile_id="P-INVALID",
        ),
        make_match_profile(profile_id="P-VALID"),
    ]
    request = make_match_request()

    with pytest.raises(ValueError, match="P-INVALID"):
        rank_mentor_matches(profiles, request)


def _ranking_tuple(result):
    return (
        result.profile_id,
        result.total_score,
        result.topic_competence_score,
        result.satisfied_topic_count,
        result.frequency_score,
    )


def test_current_data_ranking_is_deterministic_complete_and_file_safe():
    source_files = [
        DATA_DIR / "profiles.json",
        DATA_DIR / "project_requirements.json",
        DATA_DIR / "mentoring_requests.json",
    ]
    before = [path.read_bytes() for path in source_files]
    profiles, _, requests = load_all_data(DATA_DIR)
    profiles_before = [profile.model_dump() for profile in profiles]
    requests_before = [request.model_dump() for request in requests]
    profile_order_before = [profile.id for profile in profiles]
    available_count = sum(profile.mentor_available for profile in profiles)
    expected_counts = {
        request.id: len(filter_mentor_candidates(profiles, request))
        for request in requests
    }
    first_runs = {
        request.id: rank_mentor_matches(profiles, request)
        for request in requests
    }
    second_runs = {
        request.id: rank_mentor_matches(profiles, request)
        for request in requests
    }
    reversed_runs = {
        request.id: rank_mentor_matches(list(reversed(profiles)), request)
        for request in requests
    }

    assert len(profiles) == 50
    assert len(requests) == 8
    total_results = sum(len(results) for results in first_runs.values())
    assert total_results == sum(expected_counts.values())
    if all(request.mentor_availability_required for request in requests):
        assert available_count == 25
        assert total_results == available_count * len(requests) == 200

    for request in requests:
        results = first_runs[request.id]
        assert len(results) == expected_counts[request.id]
        assert all(isinstance(result, MentorMatchResult) for result in results)
        assert all(
            0.0 <= score <= 1.0
            for result in results
            for score in (
                result.total_score,
                result.topic_competence_score,
                result.language_score,
                result.frequency_score,
                result.domain_preference_score,
                *(
                    component.weighted_score
                    for component in result.score_breakdown.values()
                ),
            )
        )
        if len(results) >= 3:
            assert len(rank_mentor_matches(profiles, request, limit=3)) == 3
        assert [_ranking_tuple(result) for result in results] == [
            _ranking_tuple(result) for result in second_runs[request.id]
        ]
        assert [_ranking_tuple(result) for result in results] == [
            _ranking_tuple(result) for result in reversed_runs[request.id]
        ]

    assert [profile.id for profile in profiles] == profile_order_before
    assert [profile.model_dump() for profile in profiles] == profiles_before
    assert [request.model_dump() for request in requests] == requests_before
    assert [path.read_bytes() for path in source_files] == before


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


def test_filter_mentor_candidates_applies_required_availability_in_source_order():
    profiles, _, _ = load_all_data(DATA_DIR)
    available = next(profile for profile in profiles if profile.mentor_available)
    unavailable = next(profile for profile in profiles if not profile.mentor_available)
    source = [unavailable, available]
    required = make_request(topics=["adatelemzés"], availability_required=True)
    optional = make_request(topics=["adatelemzés"], availability_required=False)

    filtered = filter_mentor_candidates(source, required)
    all_profiles = filter_mentor_candidates(source, optional)

    assert filtered == [available]
    assert all_profiles == source
    assert filtered is not source
    assert all_profiles is not source
    assert source == [unavailable, available]


def test_filter_mentor_candidates_returns_fresh_lists():
    profiles, _, _ = load_all_data(DATA_DIR)
    request = make_request(topics=["adatelemzés"], availability_required=False)

    first = filter_mentor_candidates(profiles, request)
    second = filter_mentor_candidates(profiles, request)

    assert first is not second
    assert first == second
    assert first is not profiles
    assert [profile.id for profile in profiles] == [profile.id for profile in first]


def test_filter_mentor_candidates_accepts_empty_input():
    request = make_request(topics=["adatelemzés"])
    profiles = []

    result = filter_mentor_candidates(profiles, request)
    second_result = filter_mentor_candidates(profiles, request)

    assert result == []
    assert result is not profiles
    assert profiles == []
    assert second_result == []
    assert second_result is not result
    assert second_result is not profiles


def test_topic_scoring_uses_normalized_exact_matching_and_preserves_order():
    profile = make_profile(skills=[(" Power  BI ", 4)])
    request = make_request(topics=["power bi", "PowerBI", "missing"])

    result = _score_topics(profile, request)

    assert result.score == pytest.approx(0.8 / 3)
    assert [item.topic for item in result.topic_results] == [
        "power bi",
        "PowerBI",
        "missing",
    ]
    assert result.matched_topics == ["power bi"]
    assert result.missing_topics == ["PowerBI", "missing"]
    assert result.below_minimum_topics == []
    assert result.satisfied_topic_count == 1


@pytest.mark.parametrize("level", [1, 2, 3, 4, 5])
def test_topic_scoring_uses_skill_level_divided_by_five(level):
    result = _score_topics(
        make_profile(skills=[("adatelemzés", level)]),
        make_request(topics=["adatelemzés"]),
    )

    assert result.score == pytest.approx(level / 5.0)
    assert result.topic_results[0].partial_score == pytest.approx(level / 5.0)


def test_topic_scoring_uses_arithmetic_mean_and_missing_zero():
    result = _score_topics(
        make_profile(skills=[("első", 5), ("második", 3)]),
        make_request(topics=["első", "második", "hiányzó"]),
    )

    assert result.score == pytest.approx((1.0 + 0.6 + 0.0) / 3)
    assert result.matched_topics == ["első", "második"]
    assert result.missing_topics == ["hiányzó"]
    assert result.below_minimum_topics == []


@pytest.mark.parametrize(
    ("minimum", "level", "satisfied"),
    [(None, 1, True), (3, 3, True), (3, 5, True), (3, 2, False)],
)
def test_topic_scoring_applies_minimum_to_each_matched_topic(minimum, level, satisfied):
    result = _score_topics(
        make_profile(skills=[("adatelemzés", level)]),
        make_request(topics=["adatelemzés"], minimum=minimum),
    )

    assert result.topic_results[0].minimum_satisfied is satisfied
    assert result.satisfied_topic_count == int(satisfied)
    assert result.below_minimum_topics == ([] if satisfied else ["adatelemzés"])


def test_topic_scoring_rejects_empty_and_duplicate_topics_or_skills():
    with pytest.raises(ValueError, match="M-TEST"):
        _score_topics(make_profile(skills=[("adatelemzés", 4)]), make_request(topics=[]))
    with pytest.raises(ValueError, match="M-TEST"):
        _score_topics(
            make_profile(skills=[("adatelemzés", 4)]),
            make_request(topics=["adatelemzés", " ADATELEMZÉS "]),
        )
    with pytest.raises(ValueError, match="P-TEST"):
        _score_topics(
            make_profile(skills=[("adatelemzés", 4), (" ADATELEMZÉS ", 5)]),
            make_request(topics=["adatelemzés"]),
        )


def test_topic_scoring_is_deterministic_and_does_not_modify_inputs():
    profile = make_profile(skills=[("adatelemzés", 4), ("adatvizualizáció", 5)])
    request = make_request(topics=["adatelemzés", "adatvizualizáció"], minimum=3)
    profile_snapshot = profile.model_dump()
    request_snapshot = request.model_dump()

    first = _score_topics(profile, request)
    second = _score_topics(profile, request)

    assert first == second
    assert profile.model_dump() == profile_snapshot
    assert request.model_dump() == request_snapshot


def test_language_scoring_simple_present_missing_and_preserves_source_order():
    profile = make_language_profile(languages=[(" ANGOL ", "X1")])
    request = make_language_request(languages=["angol", "Nemet"])

    result = _score_languages(profile, request)

    assert result.score == pytest.approx(0.5)
    assert [item.language for item in result.language_results] == ["angol", "Nemet"]
    assert result.language_results[0].profile_level == "X1"
    assert result.language_results[0].minimum_required_level is None
    assert result.language_results[0].matched is True
    assert result.language_results[0].partial_score == 1.0
    assert result.missing_languages == ["Nemet"]


def test_language_scoring_simple_uses_arithmetic_mean_and_normalized_exact_matching():
    profile = make_language_profile(
        languages=[("angol", "B2"), (" német ", "C1"), ("Power BI", "A1")]
    )
    request = make_language_request(languages=[" ANGOL ", "NÉMET", "PowerBI"])

    result = _score_languages(profile, request)

    assert result.score == pytest.approx(2.0 / 3.0)
    assert result.missing_languages == ["PowerBI"]
    assert [item.language for item in result.language_results] == [
        " ANGOL ",
        "NÉMET",
        "PowerBI",
    ]


@pytest.mark.parametrize(
    ("profile_level", "minimum_level", "expected_score", "satisfied"),
    [("B2", "B2", 1.0, True), ("C1", "B2", 1.0, True), ("B1", "B2", 0.0, False)],
)
def test_language_scoring_structured_levels(
    profile_level, minimum_level, expected_score, satisfied
):
    result = _score_languages(
        make_language_profile(languages=[("angol", profile_level)]),
        make_language_request(requirements=[(" ANGOL ", minimum_level)]),
    )

    detail = result.language_results[0]
    assert result.score == expected_score
    assert detail.language == " ANGOL "
    assert detail.profile_level == profile_level
    assert detail.minimum_required_level == minimum_level
    assert detail.matched is True
    assert detail.minimum_satisfied is satisfied
    assert result.missing_languages == ([] if satisfied else [" ANGOL "])


def test_language_scoring_structured_missing_language_is_unsatisfied():
    result = _score_languages(
        make_language_profile(languages=[("német", "C1")]),
        make_language_request(requirements=[("angol", "B2")]),
    )

    detail = result.language_results[0]
    assert result.score == 0.0
    assert detail.matched is False
    assert detail.profile_level is None
    assert detail.partial_score == 0.0
    assert detail.minimum_satisfied is False
    assert result.missing_languages == ["angol"]


def test_language_scoring_rejects_duplicates_and_empty_active_lists():
    with pytest.raises(ValueError, match="M-LANG"):
        _score_languages(
            make_language_profile(languages=[("angol", "B2")]),
            make_language_request(languages=["angol", " ANGOL "]),
        )
    with pytest.raises(ValueError, match="P-LANG"):
        _score_languages(
            make_language_profile(languages=[("angol", "B2"), (" ANGOL ", "C1")]),
            make_language_request(languages=["angol"]),
        )
    with pytest.raises(ValueError, match="M-LANG"):
        _score_languages(
            make_language_profile(languages=[("angol", "B2")]),
            make_language_request(languages=[]),
        )
    with pytest.raises(ValueError, match="M-LANG"):
        _score_languages(
            make_language_profile(languages=[("angol", "B2")]),
            make_language_request(requirements=[]),
        )


def test_language_scoring_rejects_unknown_structured_levels_with_context():
    with pytest.raises(ValueError, match="X9"):
        _score_languages(
            make_language_profile(languages=[("angol", "B2")]),
            make_language_request(requirements=[("angol", "X9")]),
        )
    with pytest.raises(ValueError, match="X8"):
        _score_languages(
            make_language_profile(languages=[("angol", "X8")]),
            make_language_request(requirements=[("angol", "B2")]),
        )


def test_language_scoring_does_not_validate_unmatched_profile_level():
    result = _score_languages(
        make_language_profile(languages=[("angol", "X8")]),
        make_language_request(requirements=[("német", "B2")]),
    )

    assert result.score == 0.0
    assert result.missing_languages == ["német"]


def test_language_scoring_is_deterministic_fresh_and_non_mutating():
    profile = make_language_profile(languages=[("angol", "B2")])
    request = make_language_request(requirements=[("angol", "B1"), ("német", "B2")])
    profile_snapshot = profile.model_dump()
    request_snapshot = request.model_dump()

    first = _score_languages(profile, request)
    second = _score_languages(profile, request)

    assert first == second
    assert first is not second
    assert first.language_results is not second.language_results
    assert first.missing_languages is not second.missing_languages
    assert profile.model_dump() == profile_snapshot
    assert request.model_dump() == request_snapshot


def test_current_data_profiles_can_all_be_filtered_and_language_scored():
    paths = [
        DATA_DIR / "profiles.json",
        DATA_DIR / "project_requirements.json",
        DATA_DIR / "mentoring_requests.json",
    ]
    before = {path: path.read_bytes() for path in paths}
    profiles, _, requests = load_all_data(DATA_DIR)

    assert len(profiles) == 50
    assert len(requests) == 8
    for request in requests:
        candidates = filter_mentor_candidates(profiles, request)
        for profile in candidates:
            result = _score_languages(profile, request)
            assert 0.0 <= result.score <= 1.0
            active_count = (
                len(request.languages)
                if request.languages is not None
                else len(request.language_requirements or [])
            )
            assert len(result.language_results) == active_count

    assert {path: path.read_bytes() for path in paths} == before


@pytest.mark.parametrize(
    ("requested", "profile_frequency", "expected_difference", "expected_score", "satisfied"),
    [
        ("kéthetente", "kéthetente", 0, 1.0, True),
        ("kéthetente", "hetente", 1, 1.0, True),
        ("havonta", "hetente", 2, 1.0, True),
        ("kéthetente", "havonta", -1, 0.5, False),
        ("kéthetente", "negyedévente", -2, 0.0, False),
        ("havonta", "negyedévente", -1, 0.5, False),
    ],
)
def test_frequency_scoring_applies_rank_rules(
    requested, profile_frequency, expected_difference, expected_score, satisfied
):
    profile = make_profile(skills=[], profile_id="P-FREQ")
    profile = profile.model_copy(update={"mentoring_frequency": profile_frequency})
    result = _score_frequency(profile, make_frequency_request(frequency=requested))

    assert isinstance(result, MentorFrequencyResult)
    assert result.requested_frequency == requested
    assert result.profile_frequency == profile_frequency
    assert result.rank_difference == expected_difference
    assert result.score == expected_score
    assert result.satisfied is satisfied


def test_frequency_scoring_preserves_source_strings_and_normalizes_lookup():
    profile = make_profile(skills=[], profile_id="P-FREQ")
    profile = profile.model_copy(update={"mentoring_frequency": " HETENTE "})
    request = make_frequency_request(frequency="  havonta  ")

    result = _score_frequency(profile, request)

    assert result.requested_frequency == "  havonta  "
    assert result.profile_frequency == " HETENTE "
    assert result.rank_difference == 2
    assert result.score == 1.0
    assert result.satisfied is True


def test_frequency_scoring_handles_missing_profile_frequency():
    profile = make_profile(skills=[], profile_id="P-FREQ", mentor_available=False)
    request = make_frequency_request(frequency="kéthetente")

    result = _score_frequency(profile, request)

    assert result == MentorFrequencyResult(
        requested_frequency="kéthetente",
        profile_frequency=None,
        rank_difference=None,
        score=0.0,
        satisfied=False,
    )


def test_frequency_scoring_rejects_unknown_values_with_context():
    with pytest.raises(ValueError, match="ismeretlen") as request_error:
        _score_frequency(
            make_profile(skills=[], profile_id="P-FREQ"),
            make_frequency_request(frequency="ismeretlen"),
        )
    assert "M-FREQ" in str(request_error.value)

    profile = make_profile(skills=[], profile_id="P-FREQ")
    profile = profile.model_copy(update={"mentoring_frequency": "ismeretlen"})
    with pytest.raises(ValueError, match="ismeretlen") as profile_error:
        _score_frequency(profile, make_frequency_request(frequency="havonta"))
    assert "P-FREQ" in str(profile_error.value)


def test_frequency_scoring_is_deterministic_fresh_and_non_mutating():
    profile = make_profile(skills=[], profile_id="P-FREQ")
    request = make_frequency_request(frequency="havonta")
    profile_snapshot = profile.model_dump()
    request_snapshot = request.model_dump()

    first = _score_frequency(profile, request)
    second = _score_frequency(profile, request)

    assert first == second
    assert first is not second
    assert profile.model_dump() == profile_snapshot
    assert request.model_dump() == request_snapshot


def test_current_data_profiles_can_all_be_filtered_and_frequency_scored():
    paths = [
        DATA_DIR / "profiles.json",
        DATA_DIR / "project_requirements.json",
        DATA_DIR / "mentoring_requests.json",
    ]
    before = {path: path.read_bytes() for path in paths}
    profiles, _, requests = load_all_data(DATA_DIR)

    assert len(profiles) == 50
    assert len(requests) == 8
    for request in requests:
        for profile in filter_mentor_candidates(profiles, request):
            result = _score_frequency(profile, request)
            assert result.score in {0.0, 0.5, 1.0}

    assert {path: path.read_bytes() for path in paths} == before


def test_domain_preference_neither_criterion_scores_one_and_preserves_free_text():
    for text in ["Hasonló terület", "Bármi", "Preferáltan más terület"]:
        result = _score_domain_preference(
            make_domain_profile(industries=["autóipar"]),
            make_domain_request(domain_preference=text),
        )

        assert isinstance(result, MentorDomainPreferenceResult)
        assert result.competence_center_applicable is False
        assert result.competence_center_score is None
        assert result.industry_applicable is False
        assert result.industry_score is None
        assert result.domain_preference_score == 1.0
        assert result.domain_preference_text == text


@pytest.mark.parametrize(
    ("centers", "expected_score", "expected_matches"),
    [
        (["BI CC"], 1.0, ["BI CC"]),
        (["ACE CC"], 0.0, []),
        (["Other", " BI   CC "], 1.0, [" BI   CC "]),
    ],
)
def test_domain_preference_competence_center_scoring(
    centers, expected_score, expected_matches
):
    result = _score_domain_preference(
        make_domain_profile(competence_center="BI CC", industries=["autóipar"]),
        make_domain_request(centers=centers),
    )

    assert result.competence_center_applicable is True
    assert result.competence_center_score == expected_score
    assert result.matched_competence_centers == expected_matches
    assert result.industry_applicable is False
    assert result.domain_preference_score == expected_score


@pytest.mark.parametrize(
    ("preferences", "profile_industries", "expected_score", "expected_matches"),
    [
        (["autóipar"], ["autóipar"], 1.0, ["autóipar"]),
        (["pénzügy"], ["autóipar"], 0.0, []),
        ([" AUTÓIPAR ", "pénzügy"], ["pénzügy", "autóipar"], 1.0, ["pénzügy", "autóipar"]),
    ],
)
def test_domain_preference_industry_scoring(
    preferences, profile_industries, expected_score, expected_matches
):
    result = _score_domain_preference(
        make_domain_profile(industries=profile_industries),
        make_domain_request(industries=preferences),
    )

    assert result.industry_applicable is True
    assert result.industry_score == expected_score
    assert result.matched_industries == expected_matches
    assert result.competence_center_applicable is False
    assert result.domain_preference_score == expected_score


@pytest.mark.parametrize(
    ("centers", "industries", "expected_score"),
    [
        (["BI CC"], ["autóipar"], 1.0),
        (["BI CC"], ["pénzügy"], 0.6),
        (["ACE CC"], ["autóipar"], 0.4),
        (["ACE CC"], ["pénzügy"], 0.0),
    ],
)
def test_domain_preference_combines_competence_center_and_industry_scores(
    centers, industries, expected_score
):
    result = _score_domain_preference(
        make_domain_profile(
            competence_center="BI CC", industries=["autóipar"]
        ),
        make_domain_request(centers=centers, industries=industries),
    )

    assert result.competence_center_applicable is True
    assert result.industry_applicable is True
    assert result.domain_preference_score == expected_score


def test_domain_preference_preserves_industry_source_order_and_exact_matching():
    result = _score_domain_preference(
        make_domain_profile(
            competence_center="BI CC",
            industries=["Pénzügy", "Autóipar", "Egészségügy"],
        ),
        make_domain_request(
            industries=[" autóipar ", "pénzügy"],
            domain_preference="Bármi",
        ),
    )

    assert result.matched_industries == ["Pénzügy", "Autóipar"]
    assert result.domain_preference_text == "Bármi"

    non_identical = _score_domain_preference(
        make_domain_profile(competence_center="BI CC", industries=["Power BI"]),
        make_domain_request(industries=["PowerBI"]),
    )
    assert non_identical.matched_industries == []
    assert non_identical.industry_score == 0.0


def test_domain_preference_rejects_normalized_duplicates_with_context():
    with pytest.raises(ValueError, match="M-DOMAIN") as center_error:
        _score_domain_preference(
            make_domain_profile(),
            make_domain_request(centers=["BI CC", " bi   cc "]),
        )
    assert "preferred_competence_centers" in str(center_error.value)
    assert "bi cc" in str(center_error.value)

    with pytest.raises(ValueError, match="M-DOMAIN") as preference_error:
        _score_domain_preference(
            make_domain_profile(),
            make_domain_request(industries=["autóipar", " AUTÓIPAR "]),
        )
    assert "industry_preferences" in str(preference_error.value)
    assert "autóipar" in str(preference_error.value)

    with pytest.raises(ValueError, match="P-DOMAIN") as profile_error:
        _score_domain_preference(
            make_domain_profile(industries=["autóipar", " AUTÓIPAR "]),
            make_domain_request(industries=["autóipar"]),
        )
    assert "industry_experience" in str(profile_error.value)
    assert "autóipar" in str(profile_error.value)


def test_domain_preference_is_deterministic_fresh_and_non_mutating():
    profile = make_domain_profile(industries=["autóipar", "pénzügy"])
    request = make_domain_request(centers=["BI CC"], industries=["pénzügy"])
    profile_snapshot = profile.model_dump()
    request_snapshot = request.model_dump()

    first = _score_domain_preference(profile, request)
    second = _score_domain_preference(profile, request)

    assert first == second
    assert first is not second
    assert first.matched_competence_centers is not second.matched_competence_centers
    assert first.matched_industries is not second.matched_industries
    assert profile.model_dump() == profile_snapshot
    assert request.model_dump() == request_snapshot


def test_current_requests_have_expected_domain_preference_applicability():
    profiles, _, requests = load_all_data(DATA_DIR)
    profile = profiles[0]
    expected = {
        "MENTOR-001": (True, False),
        "MENTOR-002": (False, False),
        "MENTOR-003": (True, False),
        "MENTOR-004": (True, False),
        "MENTOR-005": (True, False),
        "MENTOR-006": (True, False),
        "MENTOR-007": (True, True),
        "MENTOR-008": (False, False),
    }

    for request in requests:
        result = _score_domain_preference(profile, request)
        assert (
            result.competence_center_applicable,
            result.industry_applicable,
        ) == expected[request.id]


def test_current_data_profiles_can_all_be_filtered_and_domain_scored():
    paths = [
        DATA_DIR / "profiles.json",
        DATA_DIR / "project_requirements.json",
        DATA_DIR / "mentoring_requests.json",
    ]
    before = {path: path.read_bytes() for path in paths}
    profiles, _, requests = load_all_data(DATA_DIR)

    assert len(profiles) == 50
    assert len(requests) == 8
    for request in requests:
        for profile in filter_mentor_candidates(profiles, request):
            result = _score_domain_preference(profile, request)
            assert 0.0 <= result.domain_preference_score <= 1.0

    assert {path: path.read_bytes() for path in paths} == before


def test_current_data_profiles_can_all_be_filtered_and_topic_scored():
    paths = [
        DATA_DIR / "profiles.json",
        DATA_DIR / "project_requirements.json",
        DATA_DIR / "mentoring_requests.json",
    ]
    before = {path: path.read_bytes() for path in paths}
    profiles, _, requests = load_all_data(DATA_DIR)

    assert len(profiles) == 50
    assert len(requests) == 8
    for request in requests:
        candidates = filter_mentor_candidates(profiles, request)
        for profile in candidates:
            result = _score_topics(profile, request)
            assert 0.0 <= result.score <= 1.0
            assert len(result.topic_results) == len(request.topics)

    assert {path: path.read_bytes() for path in paths} == before
