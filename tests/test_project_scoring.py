from copy import deepcopy

import pytest

from matching.loader import load_all_data, load_profiles, load_project_requirements
from matching.models import (
    ConsultantProfile,
    ProjectMatchResult,
    ProjectRequirement,
    ScoreComponent,
)
from matching.project_scoring import (
    _score_grade,
    _score_language_requirement,
    _score_languages,
    _score_position,
    _score_project_role,
    _score_seniority_and_role,
    rank_project_matches,
    score_project_match,
)
from test_data_files import DATA_DIR, get_profiles, get_project_requirements


def make_profile(
    *,
    profile_id="P-TEST",
    grade="T2",
    position="szakértő",
    skills=None,
    industries=None,
    roles=None,
    languages=None,
):
    data = deepcopy(get_profiles()[0])
    data["id"] = profile_id
    data["grade"] = grade
    data["pozíció"] = position
    data["készségek_és_kompetenciák"] = (
        skills
        if skills is not None
        else [{"megnevezés": "Power BI", "szint": 5}]
    )
    data["iparági_tapasztalatok"] = (
        industries if industries is not None else ["bank"]
    )
    data["szakmai_tapasztalatok"] = [
        {
            "projekt": "Tesztprojekt",
            "szerep": role,
            "iparág": "bank",
            "év": 2024,
        }
        for role in (roles if roles is not None else ["elemző"])
    ]
    data["nyelvtudás"] = (
        languages
        if languages is not None
        else [
            {
                "nyelv": "angol",
                "szint": "C1",
                "nyelvvizsga": "igen",
                "nyelvvizsga_típusa": "IELTS",
            }
        ]
    )
    return ConsultantProfile.model_validate(data)


def make_requirement(
    *,
    requirement_id="PROJ-TEST",
    mandatory_skills=None,
    preferred_skills=None,
    industries=None,
    positions=None,
    minimum_grade="T2",
    roles=None,
    language_requirements=None,
    weights=None,
):
    data = deepcopy(get_project_requirements()[0])
    data["id"] = requirement_id
    data["kötelező_kompetenciák"] = (
        mandatory_skills if mandatory_skills is not None else ["Power BI"]
    )
    data["előnyt_jelent"] = (
        preferred_skills if preferred_skills is not None else []
    )
    data["iparágak"] = industries if industries is not None else ["bank"]
    data["senioritás"] = {
        "pozíciók": positions if positions is not None else ["szakértő"],
        "grade_minimum": minimum_grade,
    }
    data["elvárt_projektszerep"] = roles if roles is not None else ["elemző"]
    data["nyelvi_követelmények"] = (
        language_requirements
        if language_requirements is not None
        else [{"nyelv": "angol", "minimum_szint": "B2"}]
    )
    data["súlyok"] = (
        weights
        if weights is not None
        else {
            "kötelező_kompetenciák": 0.25,
            "iparági_tapasztalat": 0.25,
            "senioritás_projektszerep": 0.25,
            "nyelvtudás": 0.25,
        }
    )
    return ProjectRequirement.model_validate(data)


def test_normalization_matches_case_and_whitespace_but_not_powerbi():
    profile = make_profile(
        skills=[{"megnevezés": "  POWER   BI ", "szint": 5}],
    )
    requirement = make_requirement(
        mandatory_skills=["Power BI"],
        industries=[],
        roles=["other"],
        language_requirements=[{"nyelv": "angol", "minimum_szint": "B2"}],
        weights={
            "kötelező_kompetenciák": 1.0,
            "iparági_tapasztalat": 0.0,
            "senioritás_projektszerep": 0.0,
            "nyelvtudás": 0.0,
        },
    )

    matched = score_project_match(profile, requirement)
    assert matched.skills_score == pytest.approx(1.0)

    unmatched = score_project_match(
        make_profile(skills=[{"megnevezés": "PowerBI", "szint": 5}]),
        requirement,
    )
    assert unmatched.skills_score == pytest.approx(0.0)


@pytest.mark.parametrize(
    ("level", "expected"),
    [(5, 1.0), (3, 0.6)],
)
def test_mandatory_skill_score_uses_level_divided_by_five(level, expected):
    result = score_project_match(
        make_profile(skills=[{"megnevezés": "Power BI", "szint": level}]),
        make_requirement(
            industries=[],
            roles=["other"],
            weights={
                "kötelező_kompetenciák": 1.0,
                "iparági_tapasztalat": 0.0,
                "senioritás_projektszerep": 0.0,
                "nyelvtudás": 0.0,
            },
        ),
    )

    assert result.skills_score == pytest.approx(expected)


def test_missing_and_matched_mandatory_skills_are_explained():
    result = score_project_match(
        make_profile(),
        make_requirement(mandatory_skills=["Power BI", "Python"]),
    )

    assert result.matched_required_skills == ["Power BI"]
    assert result.missing_required_skills == ["Python"]
    assert "Python" in result.warnings[0]


def test_multiple_mandatory_skills_use_arithmetic_mean():
    result = score_project_match(
        make_profile(
            skills=[
                {"megnevezés": "Power BI", "szint": 5},
                {"megnevezés": "Python", "szint": 3},
            ]
        ),
        make_requirement(mandatory_skills=["Power BI", "Python"]),
    )

    assert result.skills_score == pytest.approx(0.8)


def test_duplicate_normalized_profile_skills_raise_value_error():
    with pytest.raises(ValueError) as error:
        score_project_match(
            make_profile(
                profile_id="P-DUPLICATE",
                skills=[
                    {"megnevezés": "Power BI", "szint": 4},
                    {"megnevezés": " power  bi ", "szint": 5},
                ]
            ),
            make_requirement(),
        )
    message = str(error.value)
    assert "P-DUPLICATE" in message
    assert "power bi" in message


def test_empty_mandatory_skills_raise_value_error():
    with pytest.raises(ValueError, match="mandatory skills.*empty"):
        score_project_match(make_profile(), make_requirement(mandatory_skills=[]))


def test_preferred_skills_are_collected_but_do_not_change_total_score():
    requirement_without_preferred = make_requirement(
        preferred_skills=[],
        weights={
            "kötelező_kompetenciák": 1.0,
            "iparági_tapasztalat": 0.0,
            "senioritás_projektszerep": 0.0,
            "nyelvtudás": 0.0,
        },
    )
    requirement_with_preferred = make_requirement(
        preferred_skills=[" power  bi ", "Python"],
        weights=requirement_without_preferred.model_dump(by_alias=True)["súlyok"],
    )
    profile = make_profile()

    without_preferred = score_project_match(profile, requirement_without_preferred)
    with_preferred = score_project_match(profile, requirement_with_preferred)

    assert with_preferred.matched_preferred_skills == [" power  bi "]
    assert with_preferred.total_score == without_preferred.total_score


@pytest.mark.parametrize(
    ("industries", "profile_industries", "expected"),
    [([], ["bank"], 1.0), (["bank", "energy"], ["bank"], 1.0), (["energy"], ["bank"], 0.0)],
)
def test_industry_score_rules(industries, profile_industries, expected):
    result = score_project_match(
        make_profile(industries=profile_industries),
        make_requirement(industries=industries),
    )

    assert result.industry_score == pytest.approx(expected)


def test_all_matching_industries_are_collected():
    result = score_project_match(
        make_profile(industries=[" energy ", "BANK", "bank", "Energy"]),
        make_requirement(industries=["bank", "energy"]),
    )

    assert result.matched_industries == [" energy ", "BANK"]


@pytest.mark.parametrize(
    ("profile_grade", "minimum_grade", "expected"),
    [
        ("T2", "T2", 1.0),
        ("T3", "T2", 1.0),
        ("T1", "T2", 0.5),
        ("J2", "T2", 0.0),
        ("J1", "T2", 0.0),
    ],
)
def test_grade_score_boundaries(profile_grade, minimum_grade, expected):
    result = score_project_match(
        make_profile(grade=profile_grade, position="other", roles=["other"]),
        make_requirement(
            minimum_grade=minimum_grade,
            positions=["szakértő"],
            roles=["elemző"],
        ),
    )

    assert result.score_breakdown["senioritás_projektszerep"].raw_score == pytest.approx(
        expected * 0.7 * 0.5
    )


def test_position_and_project_role_matches_are_collected():
    result = score_project_match(make_profile(), make_requirement())

    assert result.seniority_role_score == pytest.approx(1.0)
    assert result.matched_project_roles == ["elemző"]


def test_grade_helper_is_case_insensitive_and_returns_rank_details():
    profile = make_profile(grade=" t2 ")
    requirement = make_requirement(minimum_grade="T2")

    grade_score, meets_minimum, rank_difference = _score_grade(profile, requirement)

    assert grade_score == 1.0
    assert meets_minimum is True
    assert rank_difference == 0


def test_unknown_grade_errors_identify_source_and_value():
    with pytest.raises(ValueError, match="unknown profile grade.*X9"):
        _score_grade(make_profile(grade="X9"), make_requirement())
    with pytest.raises(ValueError, match="unknown minimum grade from requirement.*X9"):
        _score_grade(make_profile(), make_requirement(minimum_grade="X9"))


def test_position_helper_scores_match_and_mismatch():
    profile = make_profile(position="  SZAKÉRTŐ ")
    matching_requirement = make_requirement(positions=["szakértő"])
    mismatching_requirement = make_requirement(positions=["menedzser"])

    assert _score_position(profile, matching_requirement) == (1.0, True)
    assert _score_position(profile, mismatching_requirement) == (0.0, False)


def test_empty_accepted_positions_raise_value_error():
    with pytest.raises(ValueError, match="positions cannot be empty"):
        _score_position(make_profile(), make_requirement(positions=[]))


@pytest.mark.parametrize(
    ("profile_grade", "position", "expected"),
    [("T2", "other", 0.7), ("T1", "szakértő", 0.65)],
)
def test_seniority_score_uses_seventy_thirty_combination(
    profile_grade, position, expected
):
    details = _score_seniority_and_role(
        make_profile(grade=profile_grade, position=position, roles=["other"]),
        make_requirement(positions=["szakértő"], roles=["elemző"]),
    )

    assert details.seniority_score == pytest.approx(expected)


def test_project_role_helper_preserves_order_and_removes_duplicates():
    profile = make_profile(
        roles=["elemző", "  ELEMZŐ ", "menedzser", "elemző"],
    )
    requirement = make_requirement(roles=["elemző", "menedzser"])

    score, matched_roles = _score_project_role(profile, requirement)

    assert score == 1.0
    assert matched_roles == ["elemző", "menedzser"]


def test_project_role_helper_rejects_similar_but_nonidentical_roles():
    score, matched_roles = _score_project_role(
        make_profile(roles=["projektmenedzsment"]),
        make_requirement(roles=["projekt menedzsment"]),
    )

    assert score == 0.0
    assert matched_roles == []


def test_empty_expected_project_roles_raise_value_error_from_helper():
    with pytest.raises(ValueError, match="project roles cannot be empty"):
        _score_project_role(make_profile(), make_requirement(roles=[]))


def test_combined_seniority_role_details_are_structured_and_complete():
    details = _score_seniority_and_role(make_profile(), make_requirement())

    assert details.grade_score == 1.0
    assert details.position_score == 1.0
    assert details.seniority_score == 1.0
    assert details.project_role_score == 1.0
    assert details.seniority_role_score == 1.0
    assert details.grade_meets_minimum is True
    assert details.position_matches is True
    assert details.grade_rank_difference == 0
    assert details.matched_project_roles == ["elemző"]


def test_seniority_role_helpers_do_not_modify_inputs_and_are_repeatable():
    profile = make_profile()
    requirement = make_requirement()
    original_profile = profile.model_dump()
    original_requirement = requirement.model_dump()

    first = _score_seniority_and_role(profile, requirement)
    second = _score_seniority_and_role(profile, requirement)

    assert first == second
    assert profile.model_dump() == original_profile
    assert requirement.model_dump() == original_requirement


@pytest.mark.parametrize("grade", ["unknown"])
def test_unknown_profile_grade_raises_value_error(grade):
    with pytest.raises(ValueError, match="unknown profile grade"):
        score_project_match(make_profile(grade=grade), make_requirement())


def test_unknown_minimum_grade_raises_value_error():
    with pytest.raises(ValueError, match="unknown minimum grade"):
        score_project_match(make_profile(), make_requirement(minimum_grade="unknown"))


def test_empty_project_roles_raise_value_error():
    with pytest.raises(ValueError, match="expected_project_roles"):
        score_project_match(make_profile(), make_requirement(roles=[]))


@pytest.mark.parametrize(
    ("profile_level", "minimum_level", "expected"),
    [("B2", "B2", 1.0), ("C1", "B2", 1.0), ("B1", "B2", 0.0)],
)
def test_language_level_boundaries(profile_level, minimum_level, expected):
    result = score_project_match(
        make_profile(
            languages=[
                {
                    "nyelv": "angol",
                    "szint": profile_level,
                    "nyelvvizsga": "igen",
                    "nyelvvizsga_típusa": "IELTS",
                }
            ]
        ),
        make_requirement(
            language_requirements=[
                {"nyelv": "angol", "minimum_szint": minimum_level}
            ],
        ),
    )

    assert result.language_score == pytest.approx(expected)


def test_missing_required_language_is_collected_but_optional_miss_is_not():
    result = score_project_match(
        make_profile(languages=[]),
        make_requirement(
            language_requirements=[
                {"nyelv": "angol", "minimum_szint": "B2", "kötelező": True},
                {"nyelv": "német", "minimum_szint": "B1", "kötelező": False},
            ],
        ),
    )

    assert result.language_score == pytest.approx(0.0)
    assert result.missing_required_languages == ["angol"]
    assert "német" not in result.missing_required_languages


@pytest.mark.parametrize(
    ("requirements", "expected"),
    [
        ([{"nyelv": "angol", "minimum_szint": "B2"}], 1.0),
        ([{"nyelv": "angol", "minimum_szint": "B2", "kötelező": False}], 1.0),
        (
            [
                {"nyelv": "angol", "minimum_szint": "C2", "kötelező": True},
                {"nyelv": "német", "minimum_szint": "B2", "kötelező": False},
            ],
            0.2,
        ),
    ],
)
def test_language_averaging_rules(requirements, expected):
    languages = None
    if expected == 0.2:
        languages = [
            {
                "nyelv": "angol",
                "szint": "C1",
                "nyelvvizsga": "igen",
                "nyelvvizsga_típusa": "IELTS",
            },
            {
                "nyelv": "német",
                "szint": "B2",
                "nyelvvizsga": "igen",
                "nyelvvizsga_típusa": "Goethe",
            },
        ]
    result = score_project_match(
        make_profile(languages=languages),
        make_requirement(language_requirements=requirements),
    )

    assert result.language_score == pytest.approx(expected)


def test_unknown_language_levels_raise_value_error():
    with pytest.raises(ValueError, match="unknown profile language level"):
        score_project_match(
            make_profile(
                languages=[
                    {
                        "nyelv": "angol",
                        "szint": "X1",
                        "nyelvvizsga": "nem",
                        "nyelvvizsga_típusa": "",
                    }
                ]
            ),
            make_requirement(),
        )

    with pytest.raises(ValueError, match="unknown required language level"):
        score_project_match(
            make_profile(),
            make_requirement(
                language_requirements=[{"nyelv": "angol", "minimum_szint": "X1"}]
            ),
        )


def test_empty_language_requirements_raise_value_error():
    with pytest.raises(ValueError, match="language_requirements"):
        score_project_match(make_profile(), make_requirement(language_requirements=[]))


@pytest.mark.parametrize(
    ("profile_level", "minimum_level", "expected"),
    [("B2", "B2", 1.0), ("C1", "B2", 1.0), ("B1", "B2", 0.0)],
)
def test_language_requirement_helper_scores_level_boundaries(
    profile_level, minimum_level, expected
):
    details = _score_language_requirement(
        make_profile(
            languages=[
                {
                    "nyelv": "angol",
                    "szint": profile_level,
                    "nyelvvizsga": "igen",
                    "nyelvvizsga_típusa": "IELTS",
                }
            ]
        ),
        make_requirement(
            language_requirements=[
                {"nyelv": "angol", "minimum_szint": minimum_level}
            ]
        ).language_requirements[0],
    )

    assert details.partial_score == expected
    assert details.matched_profile_level == profile_level
    assert details.satisfied is (expected == 1.0)
    assert details.missing is False
    assert details.below_required_level is (expected == 0.0)


def test_language_requirement_helper_handles_missing_and_normalized_names():
    profile = make_profile(
        languages=[
            {
                "nyelv": "  ANGOL ",
                "szint": "B2",
                "nyelvvizsga": "igen",
                "nyelvvizsga_típusa": "IELTS",
            }
        ]
    )
    matching = _score_language_requirement(
        profile,
        make_requirement(
            language_requirements=[{"nyelv": " angol ", "minimum_szint": "B2"}]
        ).language_requirements[0],
    )
    missing = _score_language_requirement(
        profile,
        make_requirement(
            language_requirements=[
                {"nyelv": "üzleti angol", "minimum_szint": "B2"}
            ]
        ).language_requirements[0],
    )

    assert matching.partial_score == 1.0
    assert matching.matched_profile_level == "B2"
    assert missing.partial_score == 0.0
    assert missing.matched_profile_level is None
    assert missing.missing is True


def test_unknown_language_levels_identify_source_and_value():
    with pytest.raises(ValueError, match="unknown profile language level.*X9"):
        _score_language_requirement(
            make_profile(
                languages=[
                    {
                        "nyelv": "angol",
                        "szint": "X9",
                        "nyelvvizsga": "nem",
                        "nyelvvizsga_típusa": "",
                    }
                ]
            ),
            make_requirement().language_requirements[0],
        )

    with pytest.raises(ValueError, match="unknown required language level.*X9"):
        _score_language_requirement(
            make_profile(),
            make_requirement(
                language_requirements=[{"nyelv": "angol", "minimum_szint": "X9"}]
            ).language_requirements[0],
        )


def test_duplicate_normalized_profile_languages_raise_with_profile_context():
    with pytest.raises(ValueError, match="P-LANGUAGE-DUPLICATE.*angol"):
        _score_languages(
            make_profile(
                profile_id="P-LANGUAGE-DUPLICATE",
                languages=[
                    {
                        "nyelv": "angol",
                        "szint": "B2",
                        "nyelvvizsga": "igen",
                        "nyelvvizsga_típusa": "IELTS",
                    },
                    {
                        "nyelv": " ANGOL ",
                        "szint": "C1",
                        "nyelvvizsga": "igen",
                        "nyelvvizsga_típusa": "IELTS",
                    },
                ],
            ),
            make_requirement(),
        )


def test_language_score_uses_required_optional_averages_and_preserves_order():
    profile = make_profile(
        languages=[
            {
                "nyelv": "angol",
                "szint": "C1",
                "nyelvvizsga": "igen",
                "nyelvvizsga_típusa": "IELTS",
            },
            {
                "nyelv": "német",
                "szint": "B1",
                "nyelvvizsga": "igen",
                "nyelvvizsga_típusa": "Goethe",
            },
        ]
    )
    details = _score_languages(
        profile,
        make_requirement(
            language_requirements=[
                {"nyelv": "angol", "minimum_szint": "C2", "kötelező": True},
                {"nyelv": "német", "minimum_szint": "B1", "kötelező": False},
                {"nyelv": "francia", "minimum_szint": "B2", "kötelező": True},
            ]
        ),
    )

    assert details.language_score == pytest.approx(0.2)
    assert [item.language for item in details.requirement_scores] == [
        "angol",
        "német",
        "francia",
    ]
    assert details.missing_required_languages == ["angol", "francia"]
    assert details.requirement_scores[1].required is False


@pytest.mark.parametrize(
    "language_requirements",
    [
        [
            {"nyelv": "angol", "minimum_szint": "B2", "kötelező": True},
            {"nyelv": "német", "minimum_szint": "B2", "kötelező": True},
        ],
        [
            {"nyelv": "angol", "minimum_szint": "B2", "kötelező": False},
            {"nyelv": "német", "minimum_szint": "B2", "kötelező": False},
        ],
    ],
)
def test_language_score_averages_when_requirements_have_one_type(language_requirements):
    details = _score_languages(
        make_profile(),
        make_requirement(language_requirements=language_requirements),
    )

    assert details.language_score == pytest.approx(0.5)
    assert 0.0 <= details.language_score <= 1.0


def test_language_scoring_does_not_modify_inputs_and_is_repeatable():
    profile = make_profile()
    requirement = make_requirement()
    original_profile = profile.model_dump()
    original_requirement = requirement.model_dump()

    first = _score_languages(profile, requirement)
    second = _score_languages(profile, requirement)

    assert first == second
    assert profile.model_dump() == original_profile
    assert requirement.model_dump() == original_requirement


def test_score_component_accepts_consistent_values():
    component = ScoreComponent(
        raw_score=0.8,
        weight=0.25,
        weighted_score=0.2,
        explanation="valid",
    )

    assert component.weighted_score == pytest.approx(0.2)


def test_score_component_rejects_inconsistent_weighted_score():
    with pytest.raises(ValueError, match="weighted_score"):
        ScoreComponent(
            raw_score=0.8,
            weight=0.25,
            weighted_score=0.3,
            explanation="invalid",
        )


def test_score_component_accepts_values_within_consistency_tolerance():
    ScoreComponent(
        raw_score=0.8,
        weight=0.25,
        weighted_score=0.2 + 5e-10,
        explanation="within tolerance",
    )


def test_score_component_rejects_values_outside_consistency_tolerance():
    with pytest.raises(ValueError, match="weighted_score"):
        ScoreComponent(
            raw_score=0.8,
            weight=0.25,
            weighted_score=0.2 + 2e-9,
            explanation="outside tolerance",
        )


def test_weighted_components_sum_to_total_and_explanations_are_hungarian():
    result = score_project_match(make_profile(), make_requirement())

    assert result.total_score == pytest.approx(
        sum(component.weighted_score for component in result.score_breakdown.values())
    )
    assert all(component.explanation for component in result.score_breakdown.values())
    assert any(ord(character) > 127 for character in result.score_breakdown["nyelvtudás"].explanation)


def test_score_project_match_composes_custom_weights_and_result_components():
    weight_keys = list(make_requirement().weights.model_dump(by_alias=True))
    requirement = make_requirement(
        weights=dict(zip(weight_keys, [0.4, 0.3, 0.2, 0.1]))
    )

    result = score_project_match(make_profile(), requirement)

    assert result.total_score == pytest.approx(1.0)
    assert result.status == "strong_match"
    assert all(isinstance(component, ScoreComponent) for component in result.score_breakdown.values())
    assert len(result.score_breakdown) == 4
    assert set(result.score_breakdown) == {
        "k\u00f6telez\u0151_kompetenci\u00e1k",
        "ipar\u00e1gi_tapasztalat",
        "seniorit\u00e1s_projektszerep",
        "nyelvtud\u00e1s",
    }
    assert all(
        component.weighted_score == pytest.approx(component.raw_score * component.weight)
        for component in result.score_breakdown.values()
    )


def test_project_warnings_follow_business_order_and_exclude_optional_gaps():
    base_requirement = make_requirement()
    position = base_requirement.seniority.positions[0]
    role = base_requirement.expected_project_roles[0]
    required_alias = next(
        key
        for key in base_requirement.language_requirements[0].model_dump(by_alias=True)
        if key not in {"nyelv", "minimum_szint"}
    )
    result = score_project_match(
        make_profile(
            grade="J1",
            position="other",
            industries=["bank"],
            roles=["other"],
            languages=[],
        ),
        make_requirement(
            mandatory_skills=["Python"],
            industries=["energy"],
            positions=[position],
            minimum_grade="T2",
            roles=[role],
            language_requirements=[
                {"nyelv": "angol", "minimum_szint": "B2", required_alias: True},
                {"nyelv": "német", "minimum_szint": "B1", required_alias: False},
            ],
        ),
    )

    assert len(result.warnings) == 6
    assert result.warnings[0].startswith("Hi")
    assert result.warnings[1].startswith("A profil nem rendelkezik")
    assert result.warnings[2].startswith("A profil grade-je")
    assert result.warnings[3].startswith("A profil poz")
    assert result.warnings[4].startswith("A profil kor")
    assert result.warnings[5].startswith("A profil nem teljes")
    assert not any("német" in warning for warning in result.warnings)


def test_project_explanations_distinguish_seniority_and_optional_languages():
    base_requirement = make_requirement()
    position = base_requirement.seniority.positions[0]
    role = base_requirement.expected_project_roles[0]
    required_alias = next(
        key
        for key in base_requirement.language_requirements[0].model_dump(by_alias=True)
        if key not in {"nyelv", "minimum_szint"}
    )
    result = score_project_match(
        make_profile(grade="T1", position="other", roles=["other"], languages=[]),
        make_requirement(
            positions=[position],
            roles=[role],
            language_requirements=[
                {"nyelv": "angol", "minimum_szint": "B2", required_alias: False}
            ],
        ),
    )

    seniority_explanation = next(
        component.explanation
        for key, component in result.score_breakdown.items()
        if key.startswith("seniorit")
    )
    language_explanation = next(
        component.explanation
        for key, component in result.score_breakdown.items()
        if key.startswith("nyelvtud")
    )
    assert "egy szinttel alacsonyabb" in seniority_explanation
    assert "nem egyezik" in seniority_explanation
    assert "opcionális" in language_explanation


@pytest.mark.parametrize(
    ("weights", "profile", "expected_status"),
    [
        (
            {
                "kötelező_kompetenciák": 0.75,
                "iparági_tapasztalat": 0.25,
                "senioritás_projektszerep": 0.0,
                "nyelvtudás": 0.0,
            },
            make_profile(industries=[]),
            "strong_match",
        ),
        (
            {
                "kötelező_kompetenciák": 0.5,
                "iparági_tapasztalat": 0.5,
                "senioritás_projektszerep": 0.0,
                "nyelvtudás": 0.0,
            },
            make_profile(industries=[]),
            "partial_match",
        ),
        (
            {
                "kötelező_kompetenciák": 0.25,
                "iparági_tapasztalat": 0.25,
                "senioritás_projektszerep": 0.25,
                "nyelvtudás": 0.25,
            },
            make_profile(industries=["other"], roles=["other"], languages=[]),
            "significant_gap",
        ),
    ],
)
def test_status_boundaries(weights, profile, expected_status):
    requirement = make_requirement(weights=weights)
    result = score_project_match(profile, requirement)

    assert result.status == expected_status


def test_high_score_with_missing_required_skill_is_partial_match():
    result = score_project_match(
        make_profile(),
        make_requirement(
            mandatory_skills=["Python"],
            industries=["bank"],
            weights={
                "kötelező_kompetenciák": 0.5,
                "iparági_tapasztalat": 0.5,
                "senioritás_projektszerep": 0.0,
                "nyelvtudás": 0.0,
            },
        ),
    )

    assert result.total_score == pytest.approx(0.5)
    assert result.status == "partial_match"


def test_high_score_with_missing_required_language_is_partial_match():
    result = score_project_match(
        make_profile(languages=[]),
        make_requirement(
            language_requirements=[{"nyelv": "német", "minimum_szint": "B2"}],
            industries=["bank"],
            weights={
                "kötelező_kompetenciák": 0.0,
                "iparági_tapasztalat": 0.5,
                "senioritás_projektszerep": 0.0,
                "nyelvtudás": 0.5,
            },
        ),
    )

    assert result.total_score == pytest.approx(0.5)
    assert result.status == "partial_match"


def test_ranking_is_deterministic_and_does_not_change_input_order():
    profiles = [
        make_profile(profile_id="P-002", skills=[{"megnevezés": "Power BI", "szint": 3}]),
        make_profile(profile_id="P-001", skills=[{"megnevezés": "Power BI", "szint": 5}]),
    ]
    original_order = [profile.id for profile in profiles]
    requirement = make_requirement(
        weights={
            "kötelező_kompetenciák": 1.0,
            "iparági_tapasztalat": 0.0,
            "senioritás_projektszerep": 0.0,
            "nyelvtudás": 0.0,
        },
    )

    ranked = rank_project_matches(profiles, requirement)

    assert [result.profile_id for result in ranked] == ["P-001", "P-002"]
    assert [profile.id for profile in profiles] == original_order


def test_ranking_tie_breakers():
    skill_requirement = make_requirement(
        industries=["bank"],
        weights={
            "kötelező_kompetenciák": 0.5,
            "iparági_tapasztalat": 0.5,
            "senioritás_projektszerep": 0.0,
            "nyelvtudás": 0.0,
        },
    )
    skill_profiles = [
        make_profile(profile_id="P-low", industries=["other"]),
        make_profile(profile_id="P-high", industries=["bank"], skills=[]),
    ]
    assert [
        result.profile_id for result in rank_project_matches(skill_profiles, skill_requirement)
    ] == ["P-low", "P-high"]

    preferred_requirement = make_requirement(
        preferred_skills=["Power BI"],
        weights={
            "kötelező_kompetenciák": 0.0,
            "iparági_tapasztalat": 1.0,
            "senioritás_projektszerep": 0.0,
            "nyelvtudás": 0.0,
        },
    )
    preferred_profiles = [
        make_profile(profile_id="P-no-preferred", skills=[{"megnevezés": "Other", "szint": 5}]),
        make_profile(profile_id="P-preferred"),
    ]
    assert [
        result.profile_id
        for result in rank_project_matches(preferred_profiles, preferred_requirement)
    ] == ["P-preferred", "P-no-preferred"]

    seniority_requirement = make_requirement(
        industries=["bank"],
        weights={
            "kötelező_kompetenciák": 0.0,
            "iparági_tapasztalat": 0.5,
            "senioritás_projektszerep": 0.5,
            "nyelvtudás": 0.0,
        },
    )
    seniority_profiles = [
        make_profile(
            profile_id="P-low-seniority",
            grade="J2",
            position="other",
            roles=["other"],
            industries=["bank"],
        ),
        make_profile(
            profile_id="P-high-seniority",
            grade="T2",
            position="szakértő",
            roles=["elemző"],
            industries=["other"],
        ),
    ]
    assert [
        result.profile_id
        for result in rank_project_matches(seniority_profiles, seniority_requirement)
    ] == ["P-high-seniority", "P-low-seniority"]

    id_profiles = [
        make_profile(profile_id="P-002"),
        make_profile(profile_id="P-001"),
    ]
    assert [
        result.profile_id
        for result in rank_project_matches(id_profiles, make_requirement())
    ] == ["P-001", "P-002"]


@pytest.mark.parametrize("limit, expected_count", [(None, 2), (3, 2), (0, 0)])
def test_ranking_limit(limit, expected_count):
    results = rank_project_matches(
        [make_profile(profile_id="P-1"), make_profile(profile_id="P-2")],
        make_requirement(),
        limit=limit,
    )

    assert len(results) == expected_count


def test_negative_ranking_limit_raises_value_error():
    with pytest.raises(ValueError, match="non-negative"):
        rank_project_matches([], make_requirement(), limit=-1)


@pytest.mark.parametrize("invalid_limit", [True, 3.5, "3"])
def test_invalid_ranking_limit_types_raise_type_error(invalid_limit):
    with pytest.raises(TypeError, match="integer"):
        rank_project_matches([], make_requirement(), limit=invalid_limit)


def test_ranking_returns_new_list_and_preserves_inputs():
    profiles = [
        make_profile(profile_id="P-002"),
        make_profile(profile_id="P-001"),
    ]
    requirement = make_requirement()
    original_profile_order = [profile.id for profile in profiles]
    original_profiles = [profile.model_dump() for profile in profiles]
    original_requirement = requirement.model_dump()

    first = rank_project_matches(profiles, requirement)
    second = rank_project_matches(profiles, requirement)

    assert first is not second
    assert first == second
    assert first is not profiles
    assert second is not profiles
    assert [profile.id for profile in profiles] == original_profile_order
    assert [profile.model_dump() for profile in profiles] == original_profiles
    assert requirement.model_dump() == original_requirement


def test_ranking_propagates_scoring_errors_without_partial_results():
    invalid_profile = make_profile()
    invalid_profile.skills.append(invalid_profile.skills[0])

    with pytest.raises(ValueError, match="duplicate normalized profile skill"):
        rank_project_matches([make_profile(), invalid_profile], make_requirement())


def test_current_data_ranking_is_reversible_deterministic_and_file_safe():
    profiles_path = DATA_DIR / "profiles.json"
    projects_path = DATA_DIR / "project_requirements.json"
    mentoring_path = DATA_DIR / "mentoring_requests.json"
    before = {
        path: path.read_bytes()
        for path in (profiles_path, projects_path, mentoring_path)
    }
    profiles = load_profiles(profiles_path)
    requirements = load_project_requirements(projects_path)
    original_profiles = [profile.model_dump() for profile in profiles]
    original_requirements = [requirement.model_dump() for requirement in requirements]

    def ranking_comparison_key(result: ProjectMatchResult) -> tuple[str, float, float, float, int]:
        return (
            result.profile_id,
            result.total_score,
            result.skills_score,
            result.seniority_role_score,
            len(result.matched_preferred_skills),
        )

    first_run = {
        requirement.id: [
            ranking_comparison_key(result)
            for result in rank_project_matches(profiles, requirement, limit=3)
        ]
        for requirement in requirements
    }
    second_run = {
        requirement.id: [
            ranking_comparison_key(result)
            for result in rank_project_matches(profiles, requirement, limit=3)
        ]
        for requirement in requirements
    }
    reversed_run = {
        requirement.id: [
            ranking_comparison_key(result)
            for result in rank_project_matches(list(reversed(profiles)), requirement, limit=3)
        ]
        for requirement in requirements
    }

    assert len(profiles) == 50
    assert len(requirements) == 8
    assert all(len(profile_ids) == 3 for profile_ids in first_run.values())
    assert first_run == second_run == reversed_run
    assert [profile.model_dump() for profile in profiles] == original_profiles
    assert [requirement.model_dump() for requirement in requirements] == original_requirements
    assert {path: path.read_bytes() for path in before} == before


def test_real_data_produces_400_valid_deterministic_results():
    profiles, requirements, _ = load_all_data(DATA_DIR)
    first_run = [
        score_project_match(profile, requirement)
        for requirement in requirements
        for profile in profiles
    ]
    second_run = [
        score_project_match(profile, requirement)
        for requirement in requirements
        for profile in profiles
    ]

    assert len(first_run) == 400
    assert all(isinstance(result, ProjectMatchResult) for result in first_run)
    assert all(0.0 <= result.total_score <= 1.0 for result in first_run)
    assert all(
        0.0 <= score <= 1.0
        for result in first_run
        for score in (
            result.skills_score,
            result.industry_score,
            result.seniority_role_score,
            result.language_score,
        )
    )
    assert [result.model_dump() for result in first_run] == [
        result.model_dump() for result in second_run
    ]
    assert all(
        len(rank_project_matches(profiles, requirement, limit=3)) == 3
        for requirement in requirements
    )
