from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import streamlit as st
from streamlit.navigation.page import StreamlitPage

from matching.loader import DataLoadError, load_mentoring_requests
from matching.mentor_scoring import rank_mentor_matches
from matching.mentor_store import MentorStoreError, load_mentor_requirements, save_mentor_requirement
from matching.models import ConsultantProfile, MentoringRequest, MentorMatchResult
from ui.matching_pages import render_matching_header
from ui.mentor_requirements import FIELD, render_mentor_requirement
from ui.mentor_results import render_mentor_results


SELECTED = "mentor_selected_requirement"
SEARCH = "mentor_search"
JUST_SAVED = "mentor_just_saved"
OWNER = "mentor_owner"
NEW = "Új mentorálási igény"


@dataclass
class MentorSearch:
    requirement: MentoringRequest
    profiles: list[ConsultantProfile]
    results: list[MentorMatchResult]


def _clear_draft() -> None:
    for key in list(st.session_state):
        if key.startswith(FIELD):
            del st.session_state[key]
    st.session_state.pop(SEARCH, None)


def clear_mentor_session() -> None:
    _clear_draft()
    for key in (SELECTED, JUST_SAVED, OWNER):
        st.session_state.pop(key, None)


def render_mentor_page(
    profile: ConsultantProfile,
    profiles: list[ConsultantProfile],
    seed_path: Path,
    directory: Path,
    profile_page: StreamlitPage | None = None,
) -> None:
    render_matching_header(
        ":material/groups:", "Mentorkeresés", "Ki segíthet a fejlődésedben?",
        "Add meg a fejlődési céljaidat és a mentorálási feltételeidet.",
    )
    if st.session_state.get(OWNER) != profile.id:
        clear_mentor_session()
        st.session_state[OWNER] = profile.id

    if not profile.languages or not profile.skills:
        st.info(
            "A saját profilodból hiányzik a nyelvtudás vagy a kompetenciák megadása. "
            "A profilodat kiegészítheted, a kereséshez pedig itt is megadhatod a témákat és nyelveket."
        )
        if profile_page is not None:
            st.page_link(profile_page, label="Saját profil megnyitása", icon=":material/person:")

    try:
        saved = {request.id: request for request in load_mentor_requirements(directory, profile.id)}
        seeds = load_mentoring_requests(seed_path)
    except MentorStoreError as exc:
        st.error(str(exc))
        return
    except DataLoadError:
        st.error("A mentorálási mintaigények nem olvashatók.")
        return

    predefined = {f"predefined:{request.id}": request for request in seeds}
    requirements = {**predefined, **saved}
    labels = {NEW: NEW}
    labels.update((key, f"Előre definiált – {request.name}") for key, request in predefined.items())
    labels.update((key, f"Saját – {request.name}") for key, request in saved.items())

    just_saved = st.session_state.pop(JUST_SAVED, None)
    if just_saved in saved:
        _clear_draft()
        st.session_state[SELECTED] = just_saved
        st.success("A mentorálási igényt mentettük.")
    selected = st.selectbox(
        "Mentorálási igény", list(labels),
        format_func=labels.__getitem__,
        key=SELECTED, on_change=_clear_draft,
    )
    request = render_mentor_requirement(profile, profiles, seeds, requirements.get(selected))
    is_predefined = selected in predefined
    if is_predefined:
        st.caption("A keresés az aktuális mezőkkel fut. A mentés új saját igényt hoz létre.")
    else:
        st.caption("A keresés az aktuális mezőkkel fut. Mentéssel később is előveheted az igényt.")
    with st.container(horizontal=True):
        save = st.button("Mentés saját igényként" if is_predefined else "Igény mentése", icon=":material/save:")
        search = st.button("Mentorok keresése", type="primary", icon=":material/search:")
    if save or search:
        st.session_state.pop(SEARCH, None)
        if request is None:
            st.error("Adj meg legalább egy mentorálási témát és egy nyelvet.")
        elif save:
            _save_request(directory, profile.id, request, editing=selected in saved)
        else:
            _run_search(profile, profiles, request)

    result = st.session_state.get(SEARCH)
    if result is not None and result.requirement == request and result.profiles == profiles:
        render_mentor_results(result.results, {candidate.id: candidate for candidate in profiles})
    else:
        st.session_state.pop(SEARCH, None)


def _save_request(directory: Path, owner_id: str, request: MentoringRequest, *, editing: bool) -> None:
    if not request.name:
        st.error("Mentés előtt adj nevet a mentorálási igénynek.")
        return
    if not editing:
        request = request.model_copy(update={"id": uuid4().hex})
    try:
        save_mentor_requirement(directory, owner_id, request, editing=editing)
    except MentorStoreError as exc:
        st.error(str(exc))
        return
    st.session_state[JUST_SAVED] = request.id
    st.rerun()


def _run_search(
    profile: ConsultantProfile, profiles: list[ConsultantProfile], request: MentoringRequest
) -> None:
    with st.spinner("A mentorprofilok illesztése folyamatban…"):
        try:
            candidates = [candidate for candidate in profiles if candidate.id != profile.id]
            results = rank_mentor_matches(candidates, request, limit=3)
        except ValueError:
            st.error("A keresés nem futtatható. Ellenőrizd a mentorálási igényt és a mentett profiladatokat.")
            return
    st.session_state[SEARCH] = MentorSearch(request, profiles, results)
