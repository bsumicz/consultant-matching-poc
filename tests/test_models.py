from copy import deepcopy

import pytest
from pydantic import ValidationError

from matching.models import (
    ConsultantProfile,
    MentoringRequest,
    ProjectRequirement,
)
from test_data_files import (
    get_mentoring_requests,
    get_project_requirements,
    get_profiles,
)


def representative_profile() -> dict:
    return {
        "id": "P-TEST",
        "név": "Teszt Elek",
        "pozíció": "szakértő",
        "grade": "T3",
        "cc": "TEST CC",
        "nyelvtudás": [
            {
                "nyelv": "angol",
                "szint": "B2",
                "nyelvvizsga": "igen",
                "nyelvvizsga_típusa": "általános",
            }
        ],
        "hobbi_szabadidő": [],
        "érdeklődési_kör": ["adatvizualizáció"],
        "iparági_tapasztalatok": ["bank"],
        "tanulmányok": [
            {
                "intézmény": "Teszt Egyetem",
                "képzés": "gazdaságinformatika",
                "mettől": 2016,
                "meddig": 2020,
            }
        ],
        "munkahelyek": [
            {
                "munkahely": "Teszt Tanácsadó Kft.",
                "pozíció": "szakértő",
                "mettől": 2020,
                "meddig": "jelenleg",
            }
        ],
        "készségek_és_kompetenciák": [
            {"megnevezés": "Power BI", "szint": 4},
        ],
        "eszközök": ["Microsoft Excel"],
        "szakmai_tapasztalatok": [
            {
                "projekt": "Tesztprojekt",
                "szerep": "elemző",
                "iparág": "bank",
                "év": 2024,
            }
        ],
        "mentor_elérhető": "igen",
        "mentorálás_gyakorisága": "havonta",
    }


def representative_project() -> dict:
    return {
        "id": "PROJ-TEST",
        "név": "Tesztprojekt",
        "leírás": "Teszt projektleírás",
        "iparágak": ["bank"],
        "senioritás": {
            "pozíciók": ["szakértő"],
            "grade_minimum": "T2",
        },
        "kötelező_kompetenciák": ["Power BI"],
        "előnyt_jelent": [],
        "nyelvi_követelmények": [
            {"nyelv": "angol", "minimum_szint": "B2"},
        ],
        "elvárt_projektszerep": ["elemző"],
        "súlyok": {
            "kötelező_kompetenciák": 0.5,
            "iparági_tapasztalat": 0.2,
            "senioritás_projektszerep": 0.15,
            "nyelvtudás": 0.15,
        },
    }


def representative_mentoring_request() -> dict:
    return {
        "id": "MENTOR-TEST",
        "név": "Teszt mentorálási kérés",
        "igény_leírás": "Teszt igény",
        "mentor_elérhető_kötelező": True,
        "témák": ["Power BI"],
        "minimum_kompetenciaszint": 3,
        "preferált_cc": [],
        "nyelvek": ["magyar", "angol"],
        "gyakoriság": "havonta",
        "szakterületi_preferencia": "Bármilyen szöveg elfogadható",
        "súlyok": {
            "téma_kompetencia": 0.55,
            "nyelv": 0.15,
            "gyakoriság": 0.15,
            "szakterületi_preferencia": 0.15,
        },
    }


def test_valid_representative_profile():
    profile = ConsultantProfile.model_validate(representative_profile())

    assert profile.mentor_available is True
    assert profile.mentoring_frequency == "havonta"
    assert profile.skills[0].level == 4
    assert profile.employment[0].end_year == "jelenleg"


def test_skill_level_must_be_integer_between_one_and_five():
    data = representative_profile()
    data["készségek_és_kompetenciák"][0]["szint"] = 6

    with pytest.raises(ValidationError):
        ConsultantProfile.model_validate(data)


def test_mentor_availability_accepts_only_igen_or_nem():
    data = representative_profile()
    data["mentor_elérhető"] = "maybe"

    with pytest.raises(ValidationError):
        ConsultantProfile.model_validate(data)


def test_available_mentor_requires_frequency():
    data = representative_profile()
    data["mentorálás_gyakorisága"] = ""

    with pytest.raises(ValidationError):
        ConsultantProfile.model_validate(data)


def test_unavailable_mentor_cannot_have_frequency():
    data = representative_profile()
    data["mentor_elérhető"] = "nem"

    with pytest.raises(ValidationError):
        ConsultantProfile.model_validate(data)


def test_valid_representative_project_requirement():
    project = ProjectRequirement.model_validate(representative_project())

    assert project.industry_preferred is False
    assert project.seniority.preferred_grades == []
    assert project.language_requirements[0].required is True


def test_project_weights_must_sum_to_one():
    data = representative_project()
    data["súlyok"]["nyelvtudás"] = 0.2

    with pytest.raises(ValidationError):
        ProjectRequirement.model_validate(data)


def test_valid_mentoring_request_using_nyelvek():
    request = MentoringRequest.model_validate(representative_mentoring_request())

    assert request.languages == ["magyar", "angol"]
    assert request.language_requirements is None
    assert request.domain_preference == "Bármilyen szöveg elfogadható"


def test_valid_mentoring_request_using_nyelvi_kovetelmenyek():
    data = representative_mentoring_request()
    data.pop("nyelvek")
    data["nyelvi_követelmények"] = [
        {"nyelv": "angol", "minimum_szint": "B2"},
    ]

    request = MentoringRequest.model_validate(data)

    assert request.languages is None
    assert request.language_requirements[0].required is True


def test_mentoring_weights_must_have_exact_keys():
    data = representative_mentoring_request()
    data["súlyok"]["kapcsolattartási_forma"] = 0.0

    with pytest.raises(ValidationError):
        MentoringRequest.model_validate(data)


def test_mentoring_weights_must_sum_to_one():
    data = representative_mentoring_request()
    data["súlyok"]["nyelv"] = 0.2

    with pytest.raises(ValidationError):
        MentoringRequest.model_validate(data)


def test_contact_method_is_not_accepted_at_request_level():
    data = representative_mentoring_request()
    data["kapcsolattartási_forma"] = "online"

    with pytest.raises(ValidationError):
        MentoringRequest.model_validate(data)


def test_real_profile_record_is_parsed():
    profile = ConsultantProfile.model_validate(get_profiles()[0])

    assert profile.id == get_profiles()[0]["id"]


def test_real_project_record_is_parsed():
    project = ProjectRequirement.model_validate(get_project_requirements()[0])

    assert project.id == get_project_requirements()[0]["id"]


@pytest.mark.parametrize("request_index", [0, 2])
def test_real_mentoring_records_are_parsed(request_index):
    request_data = deepcopy(get_mentoring_requests()[request_index])
    request = MentoringRequest.model_validate(request_data)

    assert request.id == request_data["id"]
