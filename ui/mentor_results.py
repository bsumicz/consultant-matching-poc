from collections.abc import Mapping, Sequence
from html import escape

import streamlit as st

from matching.models import ConsultantProfile, MentorMatchResult
from ui.cv_download import render_cv_download
from ui.profile import render_tags


COMPONENT_LABELS = {
    "téma_kompetencia": "Téma és kompetencia",
    "nyelv": "Nyelv",
    "gyakoriság": "Gyakoriság",
    "szakterületi_preferencia": "Szakterületi preferencia",
}


def _percent(score: float) -> str:
    return f"{score:.2%}".rstrip("%").rstrip("0").rstrip(".").replace(".", ",") + "%"


def render_mentor_results(
    results: Sequence[MentorMatchResult], profiles: Mapping[str, ConsultantProfile]
) -> None:
    st.header("Mentorajánlások", anchor=False)
    if not results:
        st.info("Ehhez az igényhez jelenleg nincs megjeleníthető mentor.")
        return
    st.caption(f"{len(results)} jelölt · A pontszám a megadott mentorálási igényhez mért illeszkedést mutatja.")
    for rank, result in enumerate(results, start=1):
        _render_card(rank, result, profiles[result.profile_id])


def _render_card(rank: int, result: MentorMatchResult, profile: ConsultantProfile) -> None:
    strengths, gaps = _evidence(result, profile)
    with st.container(key=f"matchit-mentor-result-{rank}", border=True, gap="small"):
        with st.container(key=f"matchit-mentor-heading-{rank}"):
            identity, score = st.columns((3, 1), gap="small", vertical_alignment="center")
            with identity:
                st.subheader(f"{rank}. {result.profile_name}", anchor=False)
                st.caption(" · ".join(value for value in (profile.position, profile.grade, profile.competence_center) if value))
            with score:
                st.metric("Illeszkedés", _percent(result.total_score))
                st.progress(result.total_score)

        st.badge("Ellenőrizendő feltételek" if gaps else "Jó illeszkedés", color="orange" if gaps else "green")
        st.write(_recommendation(result))
        if strengths:
            st.markdown("**Erősségek**")
            render_tags(strengths)
        if gaps:
            st.markdown("**Ellenőrizendő**")
            st.html('<ul class="matchit-mentor-gaps">' + "".join(f"<li>{escape(gap)}</li>" for gap in gaps) + "</ul>")

        with st.expander("Részletes illeszkedési értékelés"):
            _render_scoring(result)
        with st.expander("Mentor profiladatai"):
            _render_profile(result, profile)
        render_cv_download(profile, context="mentor")


def _recommendation(result: MentorMatchResult) -> str:
    competencies = [item.topic for item in result.topic_results if item.profile_skill_level is not None]
    tools = [item.topic for item in result.topic_results if item.tool_only]
    sentences = []
    if competencies:
        sentences.append(f"A mentor rögzített kompetenciái között szerepel {', '.join(competencies)}.")
    if tools:
        sentences.append(f"Az eszközök között {', '.join(tools)} szerepel.")
    return " ".join(sentences) or "A profilban nincs egyező kompetencia vagy eszköz a keresett témákhoz."


def _evidence(result: MentorMatchResult, profile: ConsultantProfile) -> tuple[list[str], list[str]]:
    strengths = []
    gaps = []
    for item in result.topic_results:
        if item.minimum_satisfied:
            strengths.append(f"{item.topic} · eszköz" if item.tool_only else f"{item.topic} · {item.profile_skill_level}/5")
        elif not item.matched:
            gaps.append(f"{item.topic} · nincs rögzítve a profilban.")
        elif item.tool_only:
            gaps.append(f"{item.topic} · az elvárt {item.minimum_required_level}/5-ös szint nem igazolt.")
        else:
            gaps.append(f"{item.topic} · rögzített szint {item.profile_skill_level}/5, elvárt szint {item.minimum_required_level}/5.")

    for item in result.language_results:
        if item.minimum_satisfied:
            detail = "alapértelmezett" if item.implicit_default else item.profile_level
            strengths.append(f"{item.language} · {detail}")
        elif item.profile_level:
            gaps.append(f"{item.language} · rögzített szint {item.profile_level}, elvárt szint {item.minimum_required_level}.")
        elif item.minimum_required_level:
            gaps.append(f"{item.language} · az elvárt {item.minimum_required_level} szint nincs igazolva.")
        else:
            gaps.append(f"{item.language} · nincs rögzített nyelvtudás.")

    domain = result.domain_preference_result
    strengths.extend(domain.matched_competence_centers)
    strengths.extend(domain.matched_industries)
    if domain.competence_center_applicable and not domain.matched_competence_centers:
        gaps.append("A kompetenciaközpont eltér a preferenciától.")
    if domain.industry_applicable and not domain.matched_industries:
        gaps.append("Nincs egyező iparági tapasztalat.")

    frequency = result.frequency_result
    if not profile.mentor_available:
        gaps.append("A profil nem jelzett mentorálási elérhetőséget.")
    elif frequency.satisfied:
        strengths.append(f"Mentorálás · {frequency.requested_frequency}")
    elif frequency.profile_frequency:
        gaps.append(f"Vállalt gyakoriság · {frequency.profile_frequency}. Kért gyakoriság · {frequency.requested_frequency}.")
    else:
        gaps.append("A vállalt gyakoriság nincs megadva.")
    return strengths, gaps


def _render_scoring(result: MentorMatchResult) -> None:
    rows = "".join(
        f"<tr><th scope='row'>{COMPONENT_LABELS[key]}</th><td>{_percent(item.raw_score)}</td>"
        f"<td>{_percent(item.weight)}</td><td>{_percent(item.weighted_score).removesuffix('%')} szp.</td></tr>"
        for key, item in result.score_breakdown.items()
    )
    st.html(
        '<div class="matchit-mentor-table-wrap"><table class="matchit-mentor-table">'
        '<thead><tr><th scope="col">Szempont</th><th scope="col">Részpont</th><th scope="col">Súly</th>'
        f'<th scope="col">Hozzá&shy;járulás</th></tr></thead><tbody>{rows}</tbody>'
        f'<tfoot><tr><th scope="row" colspan="3">Összesített illeszkedés</th>'
        f'<td>{_percent(result.total_score)}</td></tr></tfoot></table></div>'
    )
    st.caption("A hozzájárulás százalékpontban (szp.) szerepel.")
    domain = result.domain_preference_result
    for key, item in result.score_breakdown.items():
        explanation = item.explanation
        if key == "szakterületi_preferencia" and not (domain.competence_center_applicable or domain.industry_applicable):
            explanation += f" Rögzített preferencia hiányában az alapértelmezett részpont {_percent(item.raw_score)}."
        st.text(f"{COMPONENT_LABELS[key]} · {explanation}", width="stretch")


def _render_profile(result: MentorMatchResult, profile: ConsultantProfile) -> None:
    competencies = [
        f"{item.topic} · {item.profile_skill_level}/5"
        for item in result.topic_results if item.profile_skill_level is not None
    ]
    tools = [item.topic for item in result.topic_results if item.tool_only]
    languages = [f"{item.language} · {item.level}" for item in profile.languages]
    if any(item.implicit_default for item in result.language_results):
        languages.append("magyar · alapértelmezett")
    for label, values in (
        ("Kapcsolódó kompetenciák", competencies),
        ("Kapcsolódó eszközök", tools),
        ("Nyelvtudás", languages),
    ):
        if values:
            st.markdown(f"**{label}**")
            render_tags(values)
    availability = "Mentorálást vállal" if profile.mentor_available else "Mentorálási elérhetőséget nem jelzett"
    st.caption(" · ".join(filter(None, (availability, profile.mentoring_frequency))))

    with st.expander("Teljes profil"):
        for label, values in (
            ("Kompetenciák", [f"{item.name} · {item.level}/5" for item in profile.skills]),
            ("Eszközök", profile.tools),
            ("Iparági tapasztalat", profile.industry_experience),
            ("Érdeklődési kör", profile.interests),
            ("Hobbi és szabadidő", profile.hobbies),
        ):
            if values:
                st.markdown(f"**{label}**")
                render_tags(values)
        for label, rows in (
            (
                "Nyelvvizsgák",
                [" · ".join(filter(None, (item.language, item.certificate, item.certificate_type)))
                 for item in profile.languages if item.certificate or item.certificate_type],
            ),
            ("Projekttapasztalat", [f"{item.project} · {item.role} · {item.industry} · {item.year}"
                                   for item in profile.professional_experience]),
            ("Munkahelyek", [f"{item.employer} · {item.position} · {item.start_year}–{item.end_year}"
                             for item in profile.employment]),
            ("Tanulmányok", [f"{item.institution} · {item.program} · {item.start_year}–{item.end_year}"
                            for item in profile.education]),
        ):
            if rows:
                st.markdown(f"**{label}**")
                for row in rows:
                    st.text(row, width="stretch")
        st.caption(f"Profilazonosító · {profile.id}")
