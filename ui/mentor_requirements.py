from collections.abc import Sequence

import streamlit as st

from matching.mentor_scoring import FREQUENCY_RANK, LANGUAGE_LEVEL_RANK
from matching.models import ConsultantProfile, LanguageRequirement, MentoringRequest, MentoringWeights
from ui.project_options import select_project_values


FIELD = "mentor_field_"
DEFAULT_WEIGHTS = MentoringWeights(
    topic_competence=0.55, language=0.15, frequency=0.15, domain_preference=0.15
)


def render_mentor_requirement(
    profile: ConsultantProfile,
    profiles: Sequence[ConsultantProfile],
    seeds: Sequence[MentoringRequest],
    saved: MentoringRequest | None,
) -> MentoringRequest | None:
    prefix = f"{FIELD}{saved.id}_" if saved else FIELD
    with st.container(key="matchit-mentor-form", border=True):
        name = st.text_input("Igény neve", value=saved.name if saved else "", key=f"{prefix}name")
        description = st.text_area(
            "Fejlődési cél leírása", value=saved.description if saved else "",
            key=f"{prefix}description", help="A leírás az igényhez kerül, és nem befolyásolja a pontszámot.",
        )
        topics = _values(
            "Mentorálási témák", f"{prefix}topics",
            [skill.name for candidate in profiles for skill in candidate.skills]
            + [tool for candidate in profiles for tool in candidate.tools]
            + [topic for seed in seeds for topic in seed.topics],
            saved.topics if saved else [],
        )
        minimum = st.selectbox(
            "Minimális kompetenciaszint", [None, 1, 2, 3, 4, 5],
            index=(saved.minimum_competence_level or 0) if saved else 0,
            format_func=lambda level: "Nincs megadva" if level is None else str(level),
            key=f"{prefix}minimum",
        )
        level_required, languages, language_requirements = _render_languages(profile, profiles, seeds, saved, prefix)
        frequency = st.selectbox(
            "Mentorálás gyakorisága", list(FREQUENCY_RANK),
            index=list(FREQUENCY_RANK).index(saved.frequency) if saved and saved.frequency in FREQUENCY_RANK else 1,
            key=f"{prefix}frequency",
        )
        available = st.checkbox(
            "Csak mentorálást vállaló profilok", value=saved.mentor_availability_required if saved else True,
            key=f"{prefix}availability",
        )
        with st.expander("Szakterületi preferenciák"):
            centers = _values(
                "Preferált kompetenciaközpontok", f"{prefix}centers",
                [candidate.competence_center for candidate in profiles]
                + [center for seed in seeds for center in seed.preferred_competence_centers],
                saved.preferred_competence_centers if saved else [],
            )
            industries = _values(
                "Preferált iparágak", f"{prefix}industries",
                [industry for candidate in profiles for industry in candidate.industry_experience]
                + [industry for seed in seeds for industry in seed.industry_preferences],
                saved.industry_preferences if saved else [],
            )
            domain = st.text_input(
                "Szakterületi megjegyzés", value=saved.domain_preference if saved else "Bármi",
                key=f"{prefix}domain", help="A megjegyzés az igényhez kerül, és nem befolyásolja a pontszámot.",
            )

    if not topics or not languages:
        return None
    return MentoringRequest(
        id=saved.id if saved else "mentor-draft", name=name.strip(), description=description.strip(),
        topics=topics, minimum_competence_level=minimum, frequency=frequency,
        languages=None if level_required else languages, language_requirements=language_requirements,
        mentor_availability_required=available, preferred_competence_centers=centers,
        industry_preferences=industries, domain_preference=domain.strip() or "Bármi",
        minimum_seniority=saved.minimum_seniority if saved else None,
        weights=saved.weights if saved else DEFAULT_WEIGHTS,
    )


def _values(label: str, key: str, options: list[str], initial: list[str]) -> list[str]:
    if key not in st.session_state:
        st.session_state[key] = initial
    return select_project_values(label, options, key, custom_label=f"Új érték – {label}")


def _render_languages(
    profile: ConsultantProfile,
    profiles: Sequence[ConsultantProfile],
    seeds: Sequence[MentoringRequest],
    saved: MentoringRequest | None,
    prefix: str,
) -> tuple[bool, list[str], list[LanguageRequirement] | None]:
    saved_levels = {item.language: item for item in (saved.language_requirements or [])} if saved else {}
    languages = _values(
        "Mentorálás nyelvei", f"{prefix}languages",
        [item.language for candidate in profiles for item in candidate.languages]
        + [language for seed in seeds for language in (seed.languages or [])]
        + [item.language for seed in seeds for item in (seed.language_requirements or [])],
        (saved.languages or list(saved_levels)) if saved else [item.language for item in profile.languages],
    )
    level_required = st.checkbox(
        "Minimális nyelvi szintek megadása",
        value=bool(saved_levels), key=f"{prefix}language_levels",
    )
    if not level_required:
        return False, languages, None
    levels = list(LANGUAGE_LEVEL_RANK)
    requirements = []
    for language in languages:
        previous = saved_levels.get(language)
        default = previous.minimum_level if previous and previous.minimum_level in levels else "B2"
        level = st.selectbox(
            f"{language} – minimális nyelvi szint", levels,
            index=levels.index(default), key=f"{prefix}level_{language}",
        )
        requirements.append(LanguageRequirement(
            language=language, minimum_level=level, required=previous.required if previous else True,
        ))
    return True, languages, requirements
