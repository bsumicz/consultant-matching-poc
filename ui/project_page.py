from dataclasses import dataclass
from pathlib import Path
from typing import Any

import streamlit as st
from pydantic import ValidationError

from matching.loader import DataLoadError, load_project_requirements
from matching.models import ConsultantProfile, ProjectMatchResult, ProjectRequirement
from matching.project_scoring import rank_project_matches
from matching.project_store import (
    ProjectInputError,
    ProjectStoreError,
    load_effective_project_requirements,
    new_project_requirement,
    save_project_requirement,
    validate_project_input,
)
from ui.matching_pages import render_matching_header
from ui.project_options import CHOOSE_ONE, collect_project_options, option_key
from ui.project_requirements import LANGUAGE_ROWS, render_new_requirement, render_requirement_summary
from ui.project_results import render_project_results


EXISTING = "Meglévő projektigény"
NEW = "Új projektigény"
MODE = "project_requirement_mode"
SELECTED = "project_selected_requirement"
SEARCH = "project_search"
JUST_SAVED = "project_just_saved"


@dataclass
class ProjectSearch:
    requirement: ProjectRequirement
    results: list[ProjectMatchResult]
    context: tuple[str, dict[str, Any]]


def _clear_search() -> None:
    st.session_state.pop(SEARCH, None)


def clear_project_session() -> None:
    _clear_search()
    st.session_state.pop(JUST_SAVED, None)
    st.session_state.pop(LANGUAGE_ROWS, None)


def render_project_page(
    profiles: list[ConsultantProfile], seed_path: Path, local_directory: Path
) -> None:
    render_matching_header(
        ":material/work:",
        "Projektillesztés",
        "Kit keresel a projektedhez?",
        "Add meg a projekt elvárásait, és megtaláljuk a legjobban illeszkedő tanácsadókat.",
    )
    try:
        requirements = load_effective_project_requirements(seed_path, local_directory)
    except DataLoadError:
        st.error("A projektigények forrásfájlja hiányzik vagy hibás.")
        return
    except ProjectStoreError as exc:
        st.error(str(exc))
        if exc.path is not None:
            st.caption(f"Érintett fájl · {exc.path.name}")
        return

    saved_id = st.session_state.pop(JUST_SAVED, None)
    if saved_id is not None:
        st.session_state[MODE] = EXISTING
        st.session_state[SELECTED] = saved_id
        st.success("A projektigényt mentettük. A mentett igény már kiválasztható.")

    mode = st.segmented_control(
        "Projektigény forrása", (EXISTING, NEW),
        default=EXISTING if MODE not in st.session_state else None,
        key=MODE, on_change=_clear_search, required=True,
    )
    if mode == NEW:
        _render_new_flow(profiles, requirements, seed_path, local_directory)
    else:
        _render_existing_flow(profiles, requirements)


def _render_existing_flow(
    profiles: list[ConsultantProfile], requirements: list[ProjectRequirement]
) -> None:
    if not requirements:
        st.info("Jelenleg nincs választható projektigény. Az Új projektigény lehetőséggel rögzíthetsz egyet.")
        return
    by_id = {requirement.id: requirement for requirement in requirements}
    with st.container(key="matchit-project-requirement", border=True):
        selected = st.selectbox(
            "Projektigény kiválasztása",
            tuple(by_id),
            index=None,
            placeholder=CHOOSE_ONE,
            format_func=lambda requirement_id: by_id[requirement_id].name,
            key=SELECTED,
            on_change=_clear_search,
        )
        if selected is None:
            return
        requirement = by_id[selected]
        render_requirement_summary(requirement)
    context = (EXISTING, requirement.model_dump())
    if st.button("Tanácsadók keresése", type="primary", icon=":material/search:"):
        _run_search(profiles, requirement, context)
    _show_current_results(profiles, context)


def _render_new_flow(
    profiles: list[ConsultantProfile],
    requirements: list[ProjectRequirement],
    seed_path: Path,
    local_directory: Path,
) -> None:
    try:
        seeds = load_project_requirements(seed_path)
    except DataLoadError:
        st.error("A projektigények forrásfájlja nem olvasható.")
        return
    fields = render_new_requirement(collect_project_options(profiles, seeds))
    context = (NEW, fields)
    st.caption("A mentés elteszi az igényt későbbre. A keresés az űrlap aktuális adataival fut, mentés nélkül.")
    with st.container(horizontal=True):
        save = st.button("Projektigény mentése", icon=":material/save:")
        search = st.button("Tanácsadók keresése", type="primary", icon=":material/search:")

    if save or search:
        _clear_search()
        try:
            languages = [option_key(row["language"]) for row in fields["language_requirements"] if row["language"]]
            if len(languages) != len(set(languages)):
                raise ProjectInputError("Egy nyelv csak egyszer szerepelhet a nyelvi követelmények között.")
            requirement = new_project_requirement(fields)
            if save:
                if any(saved.model_dump(exclude={"id"}) == fields for saved in requirements):
                    st.info("Ez a projektigény már szerepel a meglévő projektigények között.")
                    return
                save_project_requirement(seed_path, local_directory, requirement)
        except ValidationError as exc:
            if any(error["loc"][:1] == ("weights",) for error in exc.errors(include_input=False)):
                st.error("Állítsd be a súlyokat úgy, hogy az összegük pontosan 100% legyen.")
            else:
                st.error("Ellenőrizd a projektigény mezőit és a megadott értékeket.")
        except (ProjectInputError, ProjectStoreError) as exc:
            st.error(str(exc))
        except DataLoadError:
            st.error("A projektigények forrásfájlja nem olvasható.")
        else:
            if save:
                st.session_state[JUST_SAVED] = requirement.id
                st.rerun()
            _run_search(profiles, requirement, context)
    _show_current_results(profiles, context)


def _run_search(
    profiles: list[ConsultantProfile],
    requirement: ProjectRequirement,
    context: tuple[str, dict[str, Any]],
) -> None:
    _clear_search()
    try:
        validate_project_input(requirement)
        with st.spinner("A tanácsadói profilok illesztése folyamatban…"):
            results = rank_project_matches(profiles, requirement, limit=3)
    except ProjectInputError as exc:
        st.error(str(exc))
    except ValueError:
        st.error("A keresés nem futtatható. Ellenőrizd a projektigényt és a mentett profiladatokat.")
    else:
        st.session_state[SEARCH] = ProjectSearch(requirement, results, context)


def _show_current_results(
    profiles: list[ConsultantProfile], context: tuple[str, dict[str, Any]]
) -> None:
    search = st.session_state.get(SEARCH)
    if search is not None and search.context == context:
        render_project_results(search.requirement, search.results, {profile.id: profile for profile in profiles})
    else:
        _clear_search()
