from collections.abc import Sequence

import streamlit as st

from matching.models import ConsultantProfile
from ui.cv_download import render_cv_download
from ui.profile_editor import (
    EDIT_SESSION,
    SAVE_NOTICE,
    SaveProfile,
    render_profile_editor,
    start_profile_edit,
)


def render_profile(profile: ConsultantProfile, save: SaveProfile) -> None:
    edit = st.session_state.get(EDIT_SESSION)
    editing = edit is not None and edit.baseline.id == profile.id
    if st.session_state.pop(SAVE_NOTICE, None) == profile.id:
        st.success("A profil módosításait mentettük.")

    _render_profile_header(profile, own_profile=True, editing=editing)
    if editing:
        render_profile_editor(edit, save)
        return
    _render_profile_details(profile)


def render_read_only_profile(profile: ConsultantProfile) -> None:
    _render_profile_header(profile)
    _render_profile_details(profile)


def _render_profile_header(
    profile: ConsultantProfile, *, own_profile: bool = False, editing: bool = False
) -> None:
    with st.container(key="matchit-profile-header", border=True, gap="small"):
        with st.container(horizontal=True, horizontal_alignment="distribute"):
            st.badge("Saját profil" if own_profile else "Tanácsadói profil", icon=":material/person:")
            if own_profile and not editing:
                with st.container(horizontal=True, gap="small"):
                    render_cv_download(profile, context="own_profile")
                    st.button(
                        "Profil szerkesztése",
                        type="primary",
                        icon=":material/edit:",
                        on_click=start_profile_edit,
                        args=(profile,),
                    )
        st.title(profile.name)
        if editing:
            st.caption("Szerkesztési mód")
        else:
            st.text(profile.position)
            render_tags((profile.grade, profile.competence_center))
            st.caption("Iparági tapasztalat")
            render_tags(profile.industry_experience)


def _render_profile_details(profile: ConsultantProfile) -> None:
    with st.container(key="matchit-profile-grid"):
        expertise, background = st.columns((1, 1), gap="medium")
        with expertise:
            render_expertise(profile)
        with background:
            render_experience(profile)

    with st.container(key="matchit-profile-extra"):
        with st.expander("További profiladatok"):
            st.subheader("Érdeklődési kör")
            render_tags(profile.interests)
            st.subheader("Hobbi és szabadidő")
            render_tags(profile.hobbies)
            st.caption(f"Profilazonosító · {profile.id}")


def render_tags(values: Sequence[str]) -> None:
    if values:
        with st.container(horizontal=True, gap="xxsmall"):
            for value in values:
                st.badge(value, color="gray")
    else:
        st.caption("Nincs megadva.")


def render_expertise(profile: ConsultantProfile, *, key_suffix: str = "") -> None:
    with st.container(key=f"matchit-profile-skills{key_suffix}", border=True):
        st.subheader("Kompetenciák")
        for skill in profile.skills:
            st.progress(skill.level / 5, text=f"{skill.name} · {skill.level}/5")
        if not profile.skills:
            st.caption("Nincs megadott kompetencia.")
        st.subheader("Eszközök")
        render_tags(profile.tools)

    with st.container(key=f"matchit-profile-languages{key_suffix}", border=True):
        st.subheader("Nyelvtudás")
        for language in profile.languages:
            with st.container(horizontal=True, vertical_alignment="center", gap="small"):
                st.text(language.language)
                st.badge(language.level)
            if language.certificate or language.certificate_type:
                details = " · ".join(
                    value for value in (language.certificate, language.certificate_type) if value
                )
                st.text(f"Nyelvvizsga: {details}")
        if not profile.languages:
            st.caption("Nincs megadott nyelvtudás.")

    with st.container(key=f"matchit-profile-mentoring{key_suffix}", border=True):
        st.subheader("Mentorálás")
        availability = "Igen" if profile.mentor_available else "Nem"
        st.text(f"Mentorálást vállal: {availability}")
        if profile.mentoring_frequency:
            st.text(f"Gyakoriság: {profile.mentoring_frequency}")


def render_experience(profile: ConsultantProfile) -> None:
    with st.container(key="matchit-profile-projects", border=True):
        st.subheader("Projekttapasztalat")
        for experience in profile.professional_experience:
            with st.container(border=True, gap="xxsmall"):
                st.text(experience.project)
                st.text(f"{experience.role} · {experience.industry} · {experience.year}")
        if not profile.professional_experience:
            st.caption("Nincs megadott projekttapasztalat.")

    with st.expander("Munkahelyek"):
        for employment in profile.employment:
            st.text(f"{employment.employer} · {employment.position}")
            st.text(f"{employment.start_year}–{employment.end_year}")
        if not profile.employment:
            st.caption("Nincs megadott munkahely.")

    with st.expander("Tanulmányok"):
        for education in profile.education:
            st.text(f"{education.institution} · {education.program}")
            st.text(f"{education.start_year}–{education.end_year}")
        if not profile.education:
            st.caption("Nincs megadott tanulmány.")
