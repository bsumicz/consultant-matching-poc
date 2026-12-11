"""Deterministic, Hungarian client-facing wording for CV content."""

import re
from collections.abc import Sequence

from .models import CVProject


_ROLE_LABELS = {
    "elemző": "elemzői",
    "szakmai szakértő": "szakértői",
    "szakértő": "szakértői",
    "munkacsomag-felelős": "munkacsomag-felelősi",
    "projektvezető": "projektvezetői",
}

# Canonical spelling for the requested terms, including when a source stores
# one of them in lowercase. Other mixed-case names retain their source spelling.
_TECHNOLOGIES = {
    name.casefold(): name for name in ("AI", "SAP", "Power BI", "Python", "SQL")
}
_TECHNOLOGY_PATTERN = re.compile(
    r"(?<!\w)(?:power bi|python|sap|sql|ai)(?!\w)", re.IGNORECASE,
)


def display_technology(value: str) -> str:
    return _TECHNOLOGY_PATTERN.sub(lambda match: _TECHNOLOGIES[match[0].casefold()], value.strip())


def display_label(value: str) -> str:
    value = display_technology(value)
    match = re.match(r"^([^\w]*)([^\W\d_][\w]*)", value)
    if not match or any(letter.isupper() for letter in match[2][1:]):
        return value
    initial = match.start(2)
    return value[:initial] + value[initial].upper() + value[initial + 1:]


def _article(value: str) -> str:
    initial = next((letter for letter in value if letter.isalpha()), "")
    return "az" if initial and initial.casefold() in "aáeéiíoóöőuúüű" else "a"


def _with_articles(values: Sequence[str]) -> str:
    return " és ".join(f"{_article(value)} {value}" for value in values)


def reliable_specialization(skills: Sequence[str]) -> str:
    """Use one or two recorded competency names as the specialization label."""
    labels = [display_label(value) for value in skills if value.strip()]
    if not labels:
        return ""
    pair = " · ".join(labels[:2])
    return pair if len(pair) <= 68 else labels[0]


def _verified_given_name(full_name: str, given_name: str | None) -> str:
    # Full names are unstructured. Only an explicit given name that forms a
    # component of the recorded name is eligible for use in the summary.
    if given_name:
        given = " ".join(given_name.split())
        name = " ".join(full_name.split())
        parts = re.compile(r"(?<!\w)" + re.escape(given) + r"(?!\w)", re.IGNORECASE)
        if given and (match := parts.search(name)):
            return match[0]
    return ""


def build_summary(
    *,
    full_name: str,
    position: str,
    skills: Sequence[str],
    projects: Sequence[CVProject],
    industries: Sequence[str],
    given_name: str | None = None,
) -> str:
    """Summarize source-backed facts without inferring duties from project titles."""
    name = _verified_given_name(full_name, given_name)
    position = display_technology(position)
    competencies = [display_technology(skill) for skill in skills if skill.strip()][:2]
    sectors = [industry.strip() for industry in industries if industry.strip()][:2]
    position_reference = f"{_article(position)} {position}"
    subject = name or display_label(position_reference)

    if competencies:
        expertise = _with_articles(competencies)
        if name:
            sentences = [f"{name} {position}, szakmai profiljában {expertise} szerepel."]
        else:
            sentences = [f"{display_label(expertise)} {position_reference} szakmai profiljának része."]
    elif sectors:
        sentences = [f"{subject} {_with_articles(sectors)} területén szerzett tapasztalatot."]
    else:
        sentences = []

    project_names = list(dict.fromkeys(
        display_label(project.project).rstrip(".") for project in projects if project.project.strip()
    ))
    if project_names:
        titles = project_names[:1]
        if len(project_names) > 1 and sum(map(len, project_names[:2])) <= 75:
            titles.append(project_names[1])
        references = " és ".join(f"{_article(title)} „{title}”" for title in titles)
        suffix = "című projekt" if len(titles) == 1 else "című projektek"
        intro = "Korábbi munkái közé tartozik" if sentences else f"{subject} korábbi munkái közé tartozik"
        sentences.append(f"{intro} {references} {suffix}.")

    role_names = list(dict.fromkeys(
        project.role.strip() for project in projects if project.role.strip()
    ))[:2]
    if role_names:
        role_labels = [_ROLE_LABELS.get(role.casefold()) for role in role_names]
        if all(role_labels):
            roles = " és ".join(dict.fromkeys(role_labels))
            experience = f"Projektjeiben {roles} szerepkörben dolgozott"
        else:
            roles = _with_articles([f"„{role}”" for role in role_names])
            experience = f"Projektszerepei között {roles} szerepel"
        if competencies and sectors:
            experience += f", iparági tapasztalatai között pedig {_with_articles(sectors)} is megtalálható"
        sentences.append(experience + ".")
    elif competencies and sectors:
        sentences.append(f"Szakmai hátteréhez {_with_articles(sectors)} területén szerzett tapasztalat is hozzátartozik.")

    # A bare profile can support only the recorded position.
    return " ".join(sentences) or (f"{name} {position}." if name else f"{display_label(position)}.")
