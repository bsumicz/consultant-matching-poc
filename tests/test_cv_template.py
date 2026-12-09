from collections.abc import Iterator
from pathlib import Path

import pytest
from pptx import Presentation


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_PATH = PROJECT_ROOT / "templates" / "consultant_cv.pptx"

REQUIRED_DYNAMIC_FIELDS = {
    "CONSULTANT_NAME",
    "POSITION",
    "COMPETENCE_CENTER",
    "RELEVANT_SKILLS",
    "TOOLS",
    "EDUCATION",
    "LANGUAGES",
    "PROJECT_SPECIFIC_SUMMARY",
    "PROJECT_1",
    "PROJECT_1_DETAILS",
    "PROJECT_2",
    "PROJECT_2_DETAILS",
    "PROJECT_3",
    "PROJECT_3_DETAILS",
    "RELEVANT_INDUSTRIES",
}


def _iter_shapes(shapes) -> Iterator:
    for shape in shapes:
        yield shape
        if hasattr(shape, "shapes"):
            yield from _iter_shapes(shape.shapes)


def _template_shapes():
    presentation = Presentation(str(TEMPLATE_PATH))
    return presentation, list(_iter_shapes(presentation.slides[0].shapes))


def test_template_file_exists():
    assert TEMPLATE_PATH.is_file()


def test_template_opens_successfully():
    presentation = Presentation(str(TEMPLATE_PATH))

    assert presentation.slides


def test_template_contains_exactly_one_slide():
    presentation = Presentation(str(TEMPLATE_PATH))

    assert len(presentation.slides) == 1


def test_template_uses_sixteen_by_nine_aspect_ratio():
    presentation = Presentation(str(TEMPLATE_PATH))
    aspect_ratio = presentation.slide_width / presentation.slide_height

    # PowerPoint stores dimensions as integer EMUs, so standard 16:9 sizes
    # can differ from the mathematical ratio by a negligible rounding error.
    assert aspect_ratio == pytest.approx(16 / 9, rel=1e-7, abs=1e-7)


def test_documented_dynamic_fields_are_present_and_unique():
    _, shapes = _template_shapes()
    shape_names = [shape.name for shape in shapes]

    assert REQUIRED_DYNAMIC_FIELDS <= set(shape_names)
    assert all(shape_names.count(name) == 1 for name in REQUIRED_DYNAMIC_FIELDS)


def test_documented_dynamic_fields_are_text_capable():
    _, shapes = _template_shapes()
    shapes_by_name = {shape.name: shape for shape in shapes}

    for field_name in REQUIRED_DYNAMIC_FIELDS:
        assert shapes_by_name[field_name].has_text_frame


def test_template_matches_documented_dynamic_field_contract():
    _, shapes = _template_shapes()
    shape_names = {shape.name for shape in shapes}

    missing_fields = REQUIRED_DYNAMIC_FIELDS - shape_names
    assert not missing_fields
