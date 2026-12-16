from collections.abc import Mapping, Sequence
from html import escape

import streamlit as st

from matching.models import ConsultantProfile, ProjectMatchResult, ProjectRequirement
from matching.project_explanations import (
    COMPONENTS,
    ProjectEvidence,
    mandatory_gap_count,
    project_evidence,
)
from ui.cv_download import render_cv_download
from ui.profile import render_read_only_profile


STATUS = {
    "strong_match": ("Erős találat", "green"),
    "partial_match": ("Részleges találat", "orange"),
    "significant_gap": ("Jelentős eltérés", "red"),
}
NO_GAPS = "Nem azonosítottunk hiányzó kötelező követelményt."


def format_percentage(score: float) -> str:
    return f"{score * 100:.1f}".removesuffix(".0").replace(".", ",") + "%"


def _score(value: float) -> str:
    return f"{value:.3f}".replace(".", ",")


def _evidence_line(text: str, *, positive: bool = False) -> None:
    kind, icon = ("confirmed", "✓") if positive else ("gap", "⚠")
    st.html(
        f'<p class="matchit-evidence matchit-evidence-{kind}">'
        f'<span aria-hidden="true">{icon}</span><span>{escape(text)}</span></p>'
    )


@st.dialog("Tanácsadói profil", width="large")
def _show_profile(profile: ConsultantProfile) -> None:
    if st.button("Vissza az eredményekhez", icon=":material/arrow_back:"):
        st.rerun()
    render_read_only_profile(profile)


def render_project_results(
    requirement: ProjectRequirement,
    results: Sequence[ProjectMatchResult],
    profiles: Mapping[str, ConsultantProfile],
) -> None:
    with st.container(key="matchit-project-overview", border=True, gap="small"):
        st.header("Ajánlott csapattagok", anchor=False)
        st.text(requirement.name)
        fulfilled = sum(mandatory_gap_count(result) == 0 for result in results)
        st.text(f"{len(results)} megjelenített jelölt · {fulfilled} jelöltnél nincs jelzett kötelező hiány")
        if results:
            st.text(f"Legmagasabb illeszkedés: {format_percentage(results[0].total_score)}")
            st.caption("A százalék a projektigényhez mért, normalizált illeszkedési pontszám.")
            if not fulfilled:
                st.warning(
                    "Figyelem: a megjelenített jelöltek közül egyik sem teljesíti "
                    "az összes kötelező követelményt."
                )
    if not results:
        st.info("Ehhez a projektigényhez jelenleg nincs megjeleníthető tanácsadói találat.")
        return
    for rank, result in enumerate(results, start=1):
        _render_result_card(
            rank,
            result,
            profiles.get(result.profile_id),
            project_evidence(result, requirement),
            requirement,
        )


def _render_result_card(
    rank: int,
    result: ProjectMatchResult,
    profile: ConsultantProfile | None,
    evidence: ProjectEvidence,
    requirement: ProjectRequirement,
) -> None:
    status, color = STATUS[result.status]
    with st.container(key=f"matchit-project-result-{rank}", border=True, gap="small"):
        identity, score = st.columns((2, 1), gap="medium")
        with identity:
            with st.container(horizontal=True, gap="xxsmall"):
                st.badge(f"#{rank}", color="blue" if rank == 1 else "gray")
                if rank == 1:
                    label = "Legmagasabb pontszám" if mandatory_gap_count(result) else "Legjobb találat"
                    st.badge(label, color="blue")
            st.subheader(result.profile_name, anchor=False)
            if profile is not None:
                st.text(f"{profile.position} · {profile.grade} · {profile.competence_center}")
        with score:
            st.metric("Illeszkedés", format_percentage(result.total_score))
            st.progress(result.total_score)
            st.badge(status, color=color)

        if rank == 1 and evidence.mandatory_gaps:
            st.warning("Figyelem: a jelölt nem teljesíti az összes kötelező követelményt.")

        strengths, gaps = st.columns(2)
        with strengths:
            st.markdown("#### Erősségek")
            if evidence.strengths:
                for item in evidence.strengths:
                    _evidence_line(item, positive=True)
            else:
                st.caption("A részletes értékeléshez nincs elegendő igazolt egyezés.")
        with gaps:
            st.markdown("#### Követelménybeli hiányosságok")
            if evidence.mandatory_gaps:
                st.caption("Kötelező követelmények")
                for item in evidence.mandatory_gaps:
                    _evidence_line(item)
            else:
                st.text(NO_GAPS)
            if evidence.other_gaps:
                st.caption("Egyéb eltérések")
                for item in evidence.other_gaps:
                    _evidence_line(item)
            if evidence.unmatched_preferences:
                st.caption("Előnyt jelentő kompetenciák")
                _evidence_line(f"A profilban nem szerepel: {', '.join(evidence.unmatched_preferences)}")

        with st.expander("Pontszámítás részletei"):
            for key, component in result.score_breakdown.items():
                st.caption(
                    f"{COMPONENTS[key]} · {_score(component.raw_score)} pont × "
                    f"{_score(component.weight)} súly = {_score(component.weighted_score)}"
                )
                st.text(component.explanation)
            if result.warnings:
                st.caption("Figyelmeztetések")
                for warning in result.warnings:
                    st.text(warning)

        if profile is not None:
            with st.container(horizontal=True, gap="small"):
                if st.button(
                    "Profil megtekintése", icon=":material/person:", key=f"project_view_{result.profile_id}"
                ):
                    _show_profile(profile)
                render_cv_download(profile, context="project", requirement=requirement)
        else:
            st.caption("Az önéletrajz nem tölthető le, mert a mentett profil nem érhető el.")
