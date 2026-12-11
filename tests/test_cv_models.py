import pytest
from pydantic import ValidationError

from cv_generation.models import CVContent, CVProject


def _valid_content(**updates) -> dict:
    content = {
        "profile_id": "P001",
        "requirement_id": "PROJ-001",
        "consultant_name": "Teszt Elek",
        "position": "Elemző",
        "competence_center": "SI&S",
        "relevant_skills": ["Power BI"],
        "tools": ["Excel"],
        "education": ["Egyetem – Képzés (2020)"],
        "languages": ["angol – B2"],
        "project_specific_summary": "Elemző munkakörben dolgozik.",
        "selected_projects": [
            {"project": "Projekt A", "details": "Elemző • bank • 2024"}
        ],
        "relevant_industries": ["bank"],
    }
    content.update(updates)
    return content


def test_cv_content_accepts_valid_exportable_content():
    content = CVContent.model_validate(_valid_content())

    assert content.profile_id == "P001"
    assert content.project_1 == "Projekt A"
    assert content.project_1_details == "Elemző • bank • 2024"
    assert content.project_2 == ""
    assert content.project_3_details == ""


def test_cv_content_rejects_extra_internal_fields():
    with pytest.raises(ValidationError):
        CVContent.model_validate(_valid_content(total_score=1.0))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("consultant_name", " "),
        ("position", ""),
        ("project_specific_summary", ""),
    ],
)
def test_cv_content_rejects_empty_required_text(field, value):
    with pytest.raises(ValidationError):
        CVContent.model_validate(_valid_content(**{field: value}))


def test_cv_content_enforces_template_item_limits():
    with pytest.raises(ValidationError):
        CVContent.model_validate(_valid_content(relevant_skills=[str(i) for i in range(7)]))
    with pytest.raises(ValidationError):
        CVContent.model_validate(
            _valid_content(
                selected_projects=[
                    {"project": str(i), "details": "details"} for i in range(4)
                ]
            )
        )


def test_cv_content_accepts_empty_specialization():
    assert CVContent.model_validate(_valid_content(competence_center="")).competence_center == ""


def test_cv_project_rejects_empty_display_values():
    with pytest.raises(ValidationError):
        CVProject(project="", details="valid")
