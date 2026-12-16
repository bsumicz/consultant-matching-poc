from copy import deepcopy
from io import BytesIO
from itertools import combinations
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.enum.text import MSO_AUTO_SIZE

from cv_generation.models import CVCareerEntry, CVContent, CVEducation, CVProject
from cv_generation.pptx_renderer import CVRenderError, render_cv_pptx


TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "consultant_cv.pptx"


@pytest.fixture
def content():
    return CVContent(
        profile_id="internal-profile",
        requirement_id="internal-requirement",
        consultant_name="Minta tanácsadó",
        position="Senior Consultant",
        competence_center="Pénzügy",
        relevant_skills=["Tervezés", "Riporting"],
        tools=["SAP", "Power BI"],
        education=["Minta Egyetem – Pénzügy (2021)"],
        languages=["Magyar – anyanyelv", "English – C1"],
        project_specific_summary="Pénzügyi tervezéssel és vezetői riportinggal foglalkozik.",
        selected_projects=[
            CVProject(project="Tervezés", details="Szakértő • Bank • 2025"),
            CVProject(project="Riporting", details="Consultant • Energia • 2024"),
            CVProject(project="Kontrolling", details="Tanácsadó • Ipar • 2023"),
        ],
        relevant_industries=["Bank", "Energy"],
    )


def _shapes(presentation):
    return {shape.name: shape for shape in presentation.slides[0].shapes}


def _render(content):
    return Presentation(BytesIO(render_cv_pptx(content, TEMPLATE)))


def _without_geometry(element):
    copy = deepcopy(element)
    for transform in copy.xpath(".//a:xfrm"):
        transform.getparent().remove(transform)
    return copy.xml


def test_fills_all_fields_and_preserves_static_shapes_and_formatting(content):
    original_bytes = TEMPLATE.read_bytes()
    template = Presentation(BytesIO(original_bytes))
    result = _render(content)
    original_shapes = _shapes(template)
    rendered_shapes = _shapes(result)
    assert len(result.slides) == 1
    assert (result.slide_width, result.slide_height) == (template.slide_width, template.slide_height)
    assert original_shapes.keys() == rendered_shapes.keys()

    expected = {
        "CONSULTANT_NAME": "Minta tanácsadó",
        "POSITION": "Senior Consultant",
        "COMPETENCE_CENTER": "Pénzügy",
        "RELEVANT_SKILLS": "Tervezés\nRiporting",
        "TOOLS": "SAP\vPower BI",
        "EDUCATION": "Minta Egyetem – Pénzügy (2021)",
        "LANGUAGES": "Magyar – anyanyelv\vEnglish – C1",
        "PROJECT_1": "Tervezés",
        "PROJECT_1_DETAILS": "Szakértő • Bank • 2025",
        "PROJECT_2": "Riporting",
        "PROJECT_2_DETAILS": "Consultant • Energia • 2024",
        "PROJECT_3": "Kontrolling",
        "PROJECT_3_DETAILS": "Tanácsadó • Ipar • 2023",
        "RELEVANT_INDUSTRIES": "Bank  •  Energy",
    }
    for name, shape in rendered_shapes.items():
        original = original_shapes[name]
        if name in expected:
            assert shape.has_text_frame
            assert shape.text == expected[name]
            assert shape.text_frame.auto_size == MSO_AUTO_SIZE.NONE
            actual_style = shape.text_frame.paragraphs[0]
            original_style = original.text_frame.paragraphs[0]
            assert actual_style.font.name == original_style.font.name
            assert actual_style.font.size == original_style.font.size
            assert actual_style.font.color.rgb == original_style.font.color.rgb
            expected_increase = .75 if name in ("RELEVANT_SKILLS", "TOOLS") else 0
            assert actual_style.line_spacing.pt == original_style.line_spacing.pt + expected_increase
            assert _without_geometry(shape._element.spPr) == _without_geometry(original._element.spPr)
        else:
            assert _without_geometry(shape._element) == _without_geometry(original._element)
    assert "{{" not in result.slides[0]._element.xml
    assert content.project_specific_summary not in result.slides[0]._element.xml
    assert "internal-profile" not in result.slides[0]._element.xml
    assert "internal-requirement" not in result.slides[0]._element.xml
    assert TEMPLATE.read_bytes() == original_bytes


def test_sparse_content_clears_unused_fields(content):
    for field in ("relevant_skills", "tools", "education", "languages", "relevant_industries"):
        setattr(content, field, [])
    content.selected_projects = content.selected_projects[:1]
    shapes = _shapes(_render(content))
    for name in (
        "RELEVANT_SKILLS", "TOOLS", "EDUCATION", "LANGUAGES", "RELEVANT_INDUSTRIES",
        "PROJECT_2", "PROJECT_2_DETAILS", "PROJECT_3", "PROJECT_3_DETAILS",
    ):
        assert shapes[name].text == ""
    assert shapes["PROJECT_1"].text == "Tervezés"
    assert _hidden(shapes["PROJECT_BACKGROUND_3"])
    assert _hidden(shapes["PROJECT_2"])
    assert _hidden(shapes["PROJECT_2_DETAILS"])
    assert not _hidden(shapes["PROJECT_BACKGROUND_1"])
    assert _hidden(shapes["LABEL_RELEVANT_SKILLS"])


def _hidden(shape):
    return shape._element.xpath("./p:nvSpPr/p:cNvPr")[0].get("hidden") == "1"


def test_empty_specialization_and_projects_hide_unused_blocks(content):
    content.competence_center = ""
    content.selected_projects = []
    shapes = _shapes(_render(content))
    for name in ("POSITION_SEPARATOR", "LABEL_PROJECTS", "RULE_PROJECTS", "PROJECT_BACKGROUND_1", "PROJECT_BACKGROUND_3"):
        assert _hidden(shapes[name])
    assert shapes["COMPETENCE_CENTER"].text == ""
    assert shapes["LABEL_RELEVANT_SKILLS"].top == shapes["LABEL_PROJECTS"].top
    assert shapes["LABEL_RELEVANT_INDUSTRIES"].top < _shapes(Presentation(TEMPLATE))["LABEL_RELEVANT_INDUSTRIES"].top


def test_capitalization_education_spacing_and_supported_contribution(content):
    content.position = "vezető tanácsadó"
    content.tools = ["power bi", "iPhone", "monday.com"]
    content.relevant_skills = ["AI és sql", "adatmodellezés", "iOS-fejlesztés"]
    content.languages = ["angol – B2"]
    content.relevant_industries = ["vegyipar"]
    content.education = [
        CVEducation(institution="Minta Egyetem", degree="Pénzügy MSc", period="2021–2023"),
        CVEducation(institution="Minta Főiskola", degree="Gazdálkodás", period="2024–jelenleg"),
    ]
    content.selected_projects[0] = CVProject(
        project="python bevezetése",
        details="elemző • vegyipar • 2025",
        contribution="adatminőségi ellenőrzéseket készített.",
    )
    shapes = _shapes(_render(content))
    assert shapes["POSITION"].text == "Vezető tanácsadó"
    assert shapes["TOOLS"].text == "Power BI\viPhone\vmonday.com"
    assert shapes["RELEVANT_SKILLS"].text == "AI és SQL\nAdatmodellezés\niOS-fejlesztés"
    assert all(
        paragraph._p.pPr.xpath("./a:buChar")[0].get("char") == "•"
        for paragraph in shapes["RELEVANT_SKILLS"].text_frame.paragraphs
    )
    assert shapes["LANGUAGES"].text == "Angol – B2"
    assert shapes["RELEVANT_INDUSTRIES"].text == "Vegyipar"
    assert shapes["PROJECT_1"].text == "Python bevezetése"
    assert shapes["PROJECT_1_DETAILS"].text == "Elemző • Vegyipar • 2025\vAdatminőségi ellenőrzéseket készített."
    education = shapes["EDUCATION"].text_frame.paragraphs
    assert [paragraph.text for paragraph in education] == [
        "Minta Egyetem", "2021–2023  ·  Pénzügy MSc",
        "Minta Főiskola", "2024–jelenleg  ·  Gazdálkodás",
    ]
    assert [paragraph.font.bold for paragraph in education] == [True, False, True, False]
    assert education[2].space_before.pt == 5
    assert str(education[1].runs[0].font.color.rgb) == "008CC8"
    text_shapes = [shape for shape in shapes.values() if shape.has_text_frame and shape.text and not _hidden(shape)]
    for a, b in combinations(text_shapes, 2):
        assert (
            a.left + a.width <= b.left or b.left + b.width <= a.left
            or a.top + a.height <= b.top or b.top + b.height <= a.top
        ), (a.name, b.name)


def test_ignores_legacy_summary_and_reduces_name_size_without_changing_name(content):
    content.consultant_name = "W" * 27
    content.project_specific_summary = ("Pénzügyi tervezés és riporting " * 9).strip()
    shapes = _shapes(_render(content))
    name = shapes["CONSULTANT_NAME"]
    assert name.text == content.consultant_name
    assert 22 <= name.text_frame.paragraphs[0].font.size.pt < 31
    assert "PROJECT_SPECIFIC_SUMMARY" not in shapes


def test_renders_combined_career_history_instead_of_legacy_education(content):
    content.career_history = [
        CVCareerEntry(organization="Minta munkahely", description="Elemző", period="2024–jelenleg"),
        CVCareerEntry(organization="Minta intézmény", description="Pénzügy MSc", period="2021–2023"),
    ]
    shapes = _shapes(_render(content))
    paragraphs = shapes["EDUCATION"].text_frame.paragraphs
    assert [paragraph.text for paragraph in paragraphs] == [
        "Minta munkahely", "2024–jelenleg  ·  Elemző",
        "Minta intézmény", "2021–2023  ·  Pénzügy MSc",
    ]
    assert [paragraph.font.bold for paragraph in paragraphs] == [True, False, True, False]
    assert str(paragraphs[1].runs[0].font.color.rgb) == "008CC8"
    assert shapes["LABEL_PROJECTS"].top < shapes["LABEL_RELEVANT_SKILLS"].top < shapes["LABEL_RELEVANT_INDUSTRIES"].top


def test_list_overflow_omits_only_complete_lower_priority_entries(content):
    first = ("Üzleti folyamatok fejlesztése " * 5).strip()
    second = ("Vezetői információs rendszerek " * 40).strip()
    content.relevant_skills = [first, second]
    skills = _shapes(_render(content))["RELEVANT_SKILLS"].text
    assert skills.replace("\v", " ") == first


def test_rejects_name_that_cannot_fit(content):
    content.consultant_name = "Árvíztűrő tükörfúrógép " * 100
    with pytest.raises(CVRenderError, match="CONSULTANT_NAME"):
        render_cv_pptx(content, TEMPLATE)


@pytest.mark.parametrize(
    ("problem", "message"),
    [
        ("missing", "Missing template fields: TOOLS"),
        ("duplicate", "Duplicate template field TOOLS"),
        ("non-text", "Template field TOOLS must be a text shape"),
        ("wrong-token", "Template field TOOLS must contain"),
        ("extra-slide", "exactly one slide"),
    ],
)
def test_rejects_invalid_template(content, tmp_path, problem, message):
    deck = Presentation(TEMPLATE)
    shapes = _shapes(deck)
    if problem == "missing":
        shapes["TOOLS"].name = "RENAMED"
    elif problem == "duplicate":
        shapes["PAGE_NUMBER"].name = "TOOLS"
    elif problem == "non-text":
        shapes["TOOLS"].name = "RENAMED"
        deck.slides[0].shapes.add_group_shape().name = "TOOLS"
    elif problem == "wrong-token":
        shapes["TOOLS"].text = "{{LANGUAGES}}"
    else:
        deck.slides.add_slide(deck.slide_layouts[6])
    path = tmp_path / "invalid.pptx"
    deck.save(path)
    with pytest.raises(CVRenderError, match=message):
        render_cv_pptx(content, path)
