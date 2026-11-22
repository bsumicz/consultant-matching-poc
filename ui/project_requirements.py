from decimal import Decimal
from typing import Any
from uuid import uuid4

import streamlit as st

from matching.models import ProjectRequirement
from matching.project_scoring import GRADE_RANK, LANGUAGE_LEVEL_RANK
from ui.profile import render_tags
from ui.project_options import (
    CHOOSE_MANY,
    CHOOSE_ONE,
    ProjectOptions,
    select_project_language,
    select_project_values,
)


WEIGHTS = {
    "mandatory_skills": ("Kötelező kompetenciák", 50),
    "industry_experience": ("Iparági tapasztalat", 20),
    "seniority_project_role": ("Senioritás és projektszerep", 15),
    "language_knowledge": ("Nyelvtudás", 15),
}
LANGUAGE_ROWS = "project_language_rows"


def _change_language_rows(remove: str | None = None) -> None:
    rows = st.session_state[LANGUAGE_ROWS]
    if remove is None:
        rows.append(uuid4().hex)
    else:
        rows.remove(remove)


def _language_fields(options: list[str]) -> list[dict[str, Any]]:
    if LANGUAGE_ROWS not in st.session_state:
        st.session_state[LANGUAGE_ROWS] = [uuid4().hex]
    languages = []
    for index, row in enumerate(st.session_state[LANGUAGE_ROWS], start=1):
        with st.container(border=True):
            name, level, required = st.columns((2, 1, 1))
            with name:
                language = select_project_language(f"Nyelv – {index}. sor", options, f"project_language_{row}")
            minimum = level.selectbox(
                "Minimumszint (A1–C2)", tuple(LANGUAGE_LEVEL_RANK), index=None,
                placeholder=CHOOSE_ONE, key=f"project_level_{row}",
            )
            mandatory = required.checkbox("Kötelező", value=True, key=f"project_required_{row}")
            st.button(
                f"{index}. nyelv eltávolítása",
                key=f"project_remove_language_{row}",
                on_click=_change_language_rows,
                args=(row,),
            )
            languages.append({"language": language.strip(), "minimum_level": minimum or "", "required": mandatory})
    st.button("Nyelvi követelmény hozzáadása", on_click=_change_language_rows, icon=":material/add:")
    return languages


def render_new_requirement(options: ProjectOptions) -> dict[str, Any]:
    with st.container(key="matchit-project-form", border=True):
        st.subheader("Projektadatok")
        st.caption("A csillaggal jelölt mezők kitöltése kötelező.")
        name = st.text_input("Projektigény neve *", key="project_name")
        description = st.text_area("Projekt leírása *", key="project_description", height=90)
        left, right = st.columns(2)
        with left:
            mandatory_skills = select_project_values(
                "Kötelező kompetenciák *", options.skills, "project_mandatory_skills",
                custom_label="Új kompetencia megadása",
            )
            positions = select_project_values(
                "Elfogadott pozíciók *", options.positions, "project_positions",
                custom_label="Új pozíció megadása",
            )
            minimum_grade = st.selectbox(
                "Minimális szenioritási szint *", tuple(GRADE_RANK), index=None,
                placeholder=CHOOSE_ONE, key="project_minimum_grade",
            )
        with right:
            preferred_skills = select_project_values(
                "Előnyt jelentő kompetenciák", options.skills, "project_preferred_skills",
                custom_label="Új kompetencia megadása",
            )
            expected_roles = select_project_values(
                "Elvárt projektszerepek *", options.roles, "project_expected_roles",
                custom_label="Új projektszerep megadása",
            )
            preferred_grades = st.multiselect(
                "Preferált szenioritási szintek", tuple(GRADE_RANK), key="project_preferred_grades",
                placeholder=CHOOSE_MANY,
                help="Tájékoztató mező. Az illesztési pontszám a minimális szintet veszi figyelembe.",
            )
        industries = select_project_values(
            "Iparágak", options.industries, "project_industries", custom_label="Új iparág megadása"
        )
        industry_preferred = st.checkbox(
            "A megadott iparági tapasztalat előnyt jelent",
            key="project_industry_preferred",
            help="Tájékoztató jelölés. Az illesztési pontszám a megadott iparágak egyezését veszi figyelembe.",
        )

    with st.container(key="matchit-project-languages", border=True):
        st.subheader("Nyelvi követelmények *")
        st.caption("Adj meg legalább egy nyelvet és minimumszintet. Nyelvenként jelölheted, hogy kötelező-e.")
        languages = _language_fields(options.languages)

    with st.expander("Illesztési súlyok"):
        st.caption("A mentéshez és a kereséshez a négy súly összege 100% legyen.")
        columns = st.columns(2)
        percentages = {
            field: columns[index % 2].number_input(
                f"{label} (%)", min_value=0, max_value=100, value=default,
                step=1, key=f"project_weight_{field}",
            )
            for index, (field, (label, default)) in enumerate(WEIGHTS.items())
        }
        st.text(f"Súlyok összege: {sum(percentages.values())}%")

    return {
        "name": name.strip(),
        "description": description.strip(),
        "industries": industries,
        "industry_preferred": industry_preferred,
        "seniority": {
            "positions": positions,
            "minimum_grade": minimum_grade or "",
            "preferred_grades": preferred_grades,
        },
        "mandatory_skills": mandatory_skills,
        "preferred_skills": preferred_skills,
        "language_requirements": languages,
        "expected_project_roles": expected_roles,
        "weights": {field: value / 100 for field, value in percentages.items()},
    }


def render_requirement_summary(requirement: ProjectRequirement) -> None:
    st.subheader(requirement.name)
    st.text(requirement.description)
    left, right = st.columns(2)
    with left:
        for label, values in (
            ("Kötelező kompetenciák", requirement.mandatory_skills),
            ("Előnyt jelentő kompetenciák", requirement.preferred_skills),
            ("Iparági tapasztalat", requirement.industries),
            ("Elvárt projektszerepek", requirement.expected_project_roles),
        ):
            st.caption(label)
            render_tags(values)
        if requirement.industries and requirement.industry_preferred:
            st.text("A megadott iparági tapasztalat előnyt jelent.")
    with right:
        st.caption("Elfogadott pozíciók")
        render_tags(requirement.seniority.positions)
        st.text(f"Minimális szenioritási szint · {requirement.seniority.minimum_grade}")
        if requirement.seniority.preferred_grades:
            st.caption("Preferált szenioritási szintek")
            render_tags(requirement.seniority.preferred_grades)
        st.caption("Nyelvi követelmények")
        for language in requirement.language_requirements:
            category = "kötelező" if language.required else "opcionális"
            st.text(f"{language.language} · {language.minimum_level} · {category}")
    with st.expander("Illesztési súlyok"):
        for field, (label, _) in WEIGHTS.items():
            percentage = Decimal(str(getattr(requirement.weights, field))) * 100
            st.text(f"{label} · {format(percentage.normalize(), 'f').replace('.', ',')}%")
