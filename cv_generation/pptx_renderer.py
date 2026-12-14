"""Render validated project CV content into the approved editable template."""

from __future__ import annotations

import re
from copy import deepcopy
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from PIL import ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.exc import PackageNotFoundError
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt

from .models import CVCareerEntry, CVContent, CVEducation
from .wording import display_label, display_technology


_LIST_SEPARATORS = {
    "TOOLS": "\n",
    "LANGUAGES": "\n",
    "RELEVANT_INDUSTRIES": "  •  ",
}
_MINIMUM_SIZES = {
    "CONSULTANT_NAME": 22,
    "POSITION": 11,
    "COMPETENCE_CENTER": 11,
    "PROJECT_1": 11,
    "PROJECT_2": 11,
    "PROJECT_3": 11,
}
_MEASUREMENT_SCALE = 4
_CAREER_GAP = 5
_LEFT_SECTIONS = ("EDUCATION", "TOOLS", "LANGUAGES")


class CVRenderError(ValueError):
    """The CV cannot be rendered safely using the supplied template."""


def _named_shapes(shapes):
    for shape in shapes:
        yield shape
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _named_shapes(shape.shapes)


@lru_cache(maxsize=32)
def _font(size: float, bold: bool) -> ImageFont.FreeTypeFont:
    filenames = (
        ("arialbd.ttf", "LiberationSans-Bold.ttf")
        if bold else ("arial.ttf", "LiberationSans-Regular.ttf")
    )
    for filename in filenames:
        try:
            return ImageFont.truetype(filename, round(size * _MEASUREMENT_SCALE))
        except OSError:
            continue
    raise CVRenderError("Text fitting requires Arial or Liberation Sans.")


def _wrap_text(
    text: str, font: ImageFont.FreeTypeFont, width: float, max_lines: int,
) -> str | None:
    lines: list[str] = []
    for source_line in text.split("\n"):
        line = ""
        for token in re.findall(r"[^ ]+ *| +", source_line):
            candidate = line + token
            if font.getlength(candidate.rstrip(" ")) <= width:
                line = candidate
                continue
            if not line.rstrip(" ") or len(lines) + 1 >= max_lines:
                return None
            lines.append(line.rstrip(" "))
            line = token.lstrip(" ")
            if font.getlength(line.rstrip(" ")) > width:
                return None
        lines.append(line.rstrip(" "))
        if len(lines) > max_lines:
            return None
    return "\v".join(lines)


def _fit_text(shape, values: str | list[str]) -> int:
    frame = shape.text_frame
    paragraph = frame.paragraphs[0]
    original_size = paragraph.font.size
    original_spacing = paragraph.line_spacing
    if original_size is None or not isinstance(original_spacing, int):
        raise CVRenderError(f"Template field {shape.name} requires fixed typography.")

    separator = _LIST_SEPARATORS.get(shape.name)
    if separator is not None:
        # Drop only complete, lower-priority entries, and keep at least one.
        candidates = [separator.join(values[:count]) for count in range(len(values), 0, -1)]
    else:
        candidates = [values]
    if not candidates or not candidates[0]:
        paragraph.text = ""
        return 0

    # Leave room for font substitution and PowerPoint's glyph positioning.
    width = (shape.width - frame.margin_left - frame.margin_right) / Pt(1)
    height = (shape.height - frame.margin_top - frame.margin_bottom) / Pt(1)
    width = width * .96 * _MEASUREMENT_SCALE
    minimum_size = _MINIMUM_SIZES.get(shape.name, 10)
    extra_spacing = .75 if shape.name == "TOOLS" else 0
    for candidate in candidates:
        candidate = _normalize_line_breaks(candidate)
        for half_points in range(round(original_size.pt * 2), round(minimum_size * 2) - 1, -1):
            size = half_points / 2
            spacing = original_spacing.pt + extra_spacing - (original_size.pt - size)
            max_lines = int((height - .75) / spacing)
            if max_lines < 1:
                continue
            font = _font(size, bool(paragraph.font.bold))
            wrapped = _wrap_text(candidate, font, width, max_lines)
            if wrapped is None:
                continue
            if size != original_size.pt:
                paragraph.font.size = Pt(size)
            if spacing != original_spacing.pt:
                paragraph.line_spacing = Pt(spacing)
            paragraph.text = wrapped
            return Pt((wrapped.count("\v") + 1) * spacing + .75)
    raise CVRenderError(f"CV text cannot fit in {shape.name} at a readable size.")


def _normalize_line_breaks(value: str) -> str:
    return value.replace("\r\n", "\n").replace("\r", "\n").replace("\v", "\n").expandtabs(4)


def _fit_career_history(shape, history: list[CVCareerEntry] | list[CVEducation | str], budget: int) -> int:
    frame = shape.text_frame
    first = frame.paragraphs[0]
    style = deepcopy(first._p.pPr)
    entries = []
    for entry in history:
        if isinstance(entry, str):
            parts = [(entry.strip(), False, "")]
        else:
            organization = entry.organization if isinstance(entry, CVCareerEntry) else entry.institution
            description = entry.description if isinstance(entry, CVCareerEntry) else entry.degree
            detail = "  ·  ".join(value for value in (entry.period, description.strip()) if value)
            parts = [(organization.strip(), True, ""), (detail, False, entry.period)]
        if lines := [(text, bold, date) for text, bold, date in parts if text]:
            entries.append(lines)
    if not entries:
        first.text = ""
        return 0

    width = (shape.width - frame.margin_left - frame.margin_right) / Pt(1) * .96 * _MEASUREMENT_SCALE
    height = (budget - frame.margin_top - frame.margin_bottom) / Pt(1)
    for count in range(len(entries), 0, -1):
        gap = _CAREER_GAP * (count - 1)
        for size in (11, 10.5, 10):
            spacing = size + 1
            max_lines = int((height - gap - .75) / spacing)
            if max_lines < 1:
                continue
            fitted = [
                (_wrap_text(_normalize_line_breaks(text), _font(size, bold), width, max_lines), bold, period,
                 _CAREER_GAP if entry_index and not part_index else 0)
                for entry_index, entry in enumerate(entries[:count])
                for part_index, (text, bold, period) in enumerate(entry)
            ]
            if any(text is None for text, _, _, _ in fitted):
                continue
            line_count = sum(text.count("\v") + 1 for text, _, _, _ in fitted)
            if line_count > max_lines:
                continue
            for index, (text, bold, period, before) in enumerate(fitted):
                paragraph = first if index == 0 else frame.add_paragraph()
                if index:
                    paragraph._p.insert(0, deepcopy(style))
                paragraph.font.bold = bold
                paragraph.font.size = Pt(size)
                paragraph.line_spacing = Pt(spacing)
                paragraph.space_before = Pt(before)
                paragraph.text = text
                if period:
                    first_run = paragraph.runs[0]
                    remainder = first_run.text[len(period):]
                    if first_run.text.startswith(period):
                        first_run.text = period
                        first_run.font.color.rgb = RGBColor.from_string("008CC8")
                        if remainder:
                            first_run._r.addnext(deepcopy(first_run._r))
                            tail = paragraph.runs[1]
                            tail.text = remainder
                            tail._r.remove(tail._r.rPr)
            return Pt(line_count * spacing + gap + .75)
    raise CVRenderError("CV text cannot fit in EDUCATION at a readable size.")


def _fit_competencies(shape, values: list[str], budget: int) -> int:
    frame = shape.text_frame
    first = frame.paragraphs[0]
    if not values:
        first.text = ""
        return 0
    indent = Pt(13)
    width = (shape.width - frame.margin_left - frame.margin_right - indent) / Pt(1) * .96 * _MEASUREMENT_SCALE
    height = (budget - frame.margin_top - frame.margin_bottom) / Pt(1)
    for count in range(len(values), 0, -1):
        for size in (11, 10.5, 10):
            spacing = size + 1.75
            max_lines = int((height - .75) / spacing)
            if max_lines < 1:
                continue
            fitted = [_wrap_text(_normalize_line_breaks(value), _font(size, False), width, max_lines)
                      for value in values[:count]]
            if any(value is None for value in fitted):
                continue
            lines = sum(value.count("\v") + 1 for value in fitted)
            if lines > max_lines:
                continue
            style = deepcopy(first._p.pPr)
            for index, value in enumerate(fitted):
                paragraph = first if index == 0 else frame.add_paragraph()
                if index:
                    paragraph._p.insert(0, deepcopy(style))
                properties = paragraph._p.pPr
                properties.set("marL", str(indent))
                properties.set("indent", str(-indent))
                bullet = OxmlElement("a:buChar")
                bullet.set("char", "•")
                properties.insert_element_before(bullet, "a:defRPr")
                paragraph.font.size = Pt(size)
                paragraph.line_spacing = Pt(spacing)
                paragraph.text = value
            return Pt(lines * spacing + .75)
    raise CVRenderError("CV text cannot fit in RELEVANT_SKILLS at a readable size.")


def _project_details(details: str, contribution: str) -> str:
    details = " • ".join(part if part == "jelenleg" else display_label(part) for part in details.split(" • "))
    if contribution.strip():
        return f"{details}\n{display_label(contribution)}"
    return details


def _hide(shape) -> None:
    shape._element.xpath("./p:nvSpPr/p:cNvPr")[0].set("hidden", "1")


def _layout_header(shapes, specialization: str) -> None:
    separator = shapes["POSITION_SEPARATOR"]
    if not specialization.strip():
        _hide(separator)
        return
    position = shapes["POSITION"]
    paragraph = position.text_frame.paragraphs[0]
    font = _font(paragraph.font.size.pt, bool(paragraph.font.bold))
    line_width = max(font.getlength(line) for line in position.text.split("\v"))
    position.width = min(position.width, Pt(line_width / _MEASUREMENT_SCALE / .96 + 5))
    separator.left = position.left + position.width + Pt(10)
    specialization_box = shapes["COMPETENCE_CENTER"]
    right_edge = specialization_box.left + specialization_box.width
    specialization_box.left = separator.left + separator.width + Pt(7)
    specialization_box.width = right_edge - specialization_box.left


def _layout_left_column(shapes, heights: dict[str, int]) -> None:
    active = [name for name in _LEFT_SECTIONS if heights[name]]
    top = shapes["LABEL_EDUCATION"].top
    available = shapes["FOOTER"].top - Pt(6) - top
    used = sum(shapes[name].top - shapes[f"LABEL_{name}"].top + heights[name] for name in active)
    gap = min(Pt(22), (available - used) // max(1, len(active) - 1))
    for name in _LEFT_SECTIONS:
        box = shapes[name]
        label = shapes[f"LABEL_{name}"]
        rule = shapes[f"RULE_{name}"]
        if not heights[name]:
            _hide(label)
            _hide(rule)
            _hide(box)
        else:
            rule.top = top + rule.top - label.top
            box.top = top + box.top - label.top
            label.top = top
            box.height = heights[name]
            top = box.top + box.height + gap


def _layout_right_column(shapes, heights: dict[str, int], project_count: int, skills: list[str]) -> None:
    top = shapes["LABEL_PROJECTS"].top

    def heading(name: str, y: int) -> int:
        label = shapes[f"LABEL_{name}"]
        rule = shapes[f"RULE_{name}"]
        rule.top = y + rule.top - label.top
        label.top = y
        return rule.top + Pt(5.5)

    if project_count:
        top = heading("PROJECTS", top)
    else:
        _hide(shapes["LABEL_PROJECTS"])
        _hide(shapes["RULE_PROJECTS"])
    for number in range(1, 4):
        title = shapes[f"PROJECT_{number}"]
        detail = shapes[f"PROJECT_{number}_DETAILS"]
        background = shapes.get(f"PROJECT_BACKGROUND_{number}")
        if number > project_count:
            _hide(title)
            _hide(detail)
            if background is not None:
                _hide(background)
            continue
        title.top = top + Pt(6)
        title.height = heights[title.name]
        detail.top = title.top + title.height + Pt(4)
        detail.height = heights[detail.name]
        bottom = detail.top + detail.height + Pt(7)
        if background is not None:
            background.top = top
            background.height = bottom - top
        top = bottom + Pt(9)

    limit = shapes["FOOTER"].top - Pt(6)
    competencies = shapes["RELEVANT_SKILLS"]
    industry = shapes["RELEVANT_INDUSTRIES"]
    if skills:
        competencies.top = heading(competencies.name, top + (Pt(4) if project_count else 0))
        industry_budget = Pt(37) + heights[industry.name] if heights[industry.name] else 0
        skills_budget = limit - competencies.top - industry_budget
        competencies.height = _fit_competencies(competencies, skills, min(Pt(105), skills_budget))
        top = competencies.top + competencies.height + Pt(10)
    else:
        competencies.text = ""
        for name in (competencies.name, "LABEL_RELEVANT_SKILLS", "RULE_RELEVANT_SKILLS"):
            _hide(shapes[name])
    if heights[industry.name]:
        industry.top = heading(industry.name, top + Pt(4))
        industry.height = heights[industry.name]
        bottom = industry.top + industry.height
    else:
        _hide(shapes["LABEL_RELEVANT_INDUSTRIES"])
        _hide(shapes["RULE_RELEVANT_INDUSTRIES"])
        bottom = top
    if bottom > limit:
        raise CVRenderError("CV text cannot fit in the right column at a readable size.")


def render_cv_pptx(content: CVContent, template_path: Path) -> bytes:
    """Fill the 14 named template text boxes and return an editable PPTX."""
    try:
        presentation = Presentation(str(template_path))
    except (PackageNotFoundError, OSError, ValueError) as exc:
        raise CVRenderError("The CV PowerPoint template could not be opened.") from exc
    if len(presentation.slides) != 1:
        raise CVRenderError("The CV template must contain exactly one slide.")

    fields = {
        "CONSULTANT_NAME": content.consultant_name,
        "POSITION": display_label(content.position),
        "COMPETENCE_CENTER": content.competence_center,
        "RELEVANT_SKILLS": "",
        "TOOLS": [display_technology(value) for value in content.tools],
        "EDUCATION": "",
        "LANGUAGES": [display_label(value) for value in content.languages],
        "RELEVANT_INDUSTRIES": [display_label(value) for value in content.relevant_industries],
    }
    for number in range(1, 4):
        project = content.selected_projects[number - 1] if number <= len(content.selected_projects) else None
        fields[f"PROJECT_{number}"] = display_label(project.project) if project else ""
        fields[f"PROJECT_{number}_DETAILS"] = _project_details(project.details, project.contribution) if project else ""

    slide_shapes = list(_named_shapes(presentation.slides[0].shapes))
    found = {}
    for shape in slide_shapes:
        if shape.name not in fields:
            continue
        if shape.name in found:
            raise CVRenderError(f"Duplicate template field {shape.name}.")
        if not shape.has_text_frame:
            raise CVRenderError(f"Template field {shape.name} must be a text shape.")
        expected = "{{" + shape.name + "}}"
        if shape.text != expected or len(shape.text_frame.paragraphs) != 1:
            raise CVRenderError(f"Template field {shape.name} must contain {expected}.")
        found[shape.name] = shape
    missing = fields.keys() - found.keys()
    if missing:
        raise CVRenderError(f"Missing template fields: {', '.join(sorted(missing))}.")

    shapes = {shape.name: shape for shape in slide_shapes}
    sections = (*_LEFT_SECTIONS, "PROJECTS", "RELEVANT_SKILLS", "RELEVANT_INDUSTRIES")
    layout_fields = {"FOOTER", "SIDEBAR", "POSITION_SEPARATOR", "PROJECT_BACKGROUND_1", "PROJECT_BACKGROUND_3"}
    layout_fields.update(f"{kind}_{name}" for kind in ("LABEL", "RULE") for name in sections)
    if missing_layout := layout_fields - shapes.keys():
        raise CVRenderError(f"Missing template layout shapes: {', '.join(sorted(missing_layout))}.")
    sidebar = shapes["SIDEBAR"]
    column_boundary = sidebar.left + sidebar.width
    if any(shapes[f"LABEL_{name}"].left >= column_boundary for name in _LEFT_SECTIONS) or any(
        shapes[f"LABEL_{name}"].left < column_boundary
        for name in ("PROJECTS", "RELEVANT_SKILLS", "RELEVANT_INDUSTRIES")
    ):
        raise CVRenderError("The CV template must use the current two-column section layout.")

    # Strip any retired summary shapes left in copies of the current template.
    for name in ("PROJECT_SPECIFIC_SUMMARY", "LABEL_PROJECT_SPECIFIC_SUMMARY", "RULE_PROJECT_SPECIFIC_SUMMARY"):
        if name in shapes:
            shape = shapes[name]
            node = shape._element
            node.getparent().remove(node)
    heights = {"POSITION": _fit_text(found["POSITION"], fields["POSITION"])}
    _layout_header(shapes, content.competence_center)
    for number, project in enumerate(content.selected_projects, 1):
        if project.contribution.strip():
            found[f"PROJECT_{number}_DETAILS"].height = Pt(51)
    for name, value in fields.items():
        if name not in ("POSITION", "EDUCATION", "RELEVANT_SKILLS"):
            heights[name] = _fit_text(found[name], value)
    left_budget = shapes["FOOTER"].top - shapes["LABEL_EDUCATION"].top - Pt(6)
    for name in _LEFT_SECTIONS:
        if name == "EDUCATION" or heights[name]:
            left_budget -= shapes[name].top - shapes[f"LABEL_{name}"].top + Pt(6)
        if name != "EDUCATION":
            left_budget -= heights[name]
    history = content.career_history or content.education
    heights["EDUCATION"] = _fit_career_history(found["EDUCATION"], history, left_budget)
    _layout_left_column(shapes, heights)
    skills = [display_label(value) for value in content.relevant_skills if value.strip()]
    _layout_right_column(shapes, heights, len(content.selected_projects), skills)
    output = BytesIO()
    presentation.save(output)
    return output.getvalue()
