from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import streamlit as st

from matching.models import ConsultantProfile, ProjectRequirement


OTHER = "Egyéb – új érték hozzáadása"
CHOOSE_ONE = "Válassz egy lehetőséget"
CHOOSE_MANY = "Válassz egy vagy több lehetőséget"


def option_key(value: str) -> str:
    return " ".join(value.casefold().split())


def _unique_sorted(values: Iterable[str]) -> list[str]:
    canonical = {}
    for value in values:
        key = option_key(value)
        if key and key != option_key(OTHER):
            canonical.setdefault(key, value.strip())
    return [canonical[key] for key in sorted(canonical)]


@dataclass(frozen=True)
class ProjectOptions:
    skills: list[str]
    positions: list[str]
    roles: list[str]
    industries: list[str]
    languages: list[str]


def collect_project_options(
    profiles: Sequence[ConsultantProfile], seeds: Sequence[ProjectRequirement]
) -> ProjectOptions:
    """Use shared profile terminology and seed requirements for the common vocabulary."""
    return ProjectOptions(
        skills=_unique_sorted([
            *(skill.name for profile in profiles for skill in profile.skills),
            *(skill for seed in seeds for skill in seed.mandatory_skills + seed.preferred_skills),
        ]),
        positions=_unique_sorted([
            *(profile.position for profile in profiles),
            *(position for seed in seeds for position in seed.seniority.positions),
        ]),
        roles=_unique_sorted([
            *(experience.role for profile in profiles for experience in profile.professional_experience),
            *(role for seed in seeds for role in seed.expected_project_roles),
        ]),
        industries=_unique_sorted([
            *(industry for profile in profiles for industry in profile.industry_experience),
            *(industry for seed in seeds for industry in seed.industries),
        ]),
        languages=_unique_sorted([
            *(language.language for profile in profiles for language in profile.languages),
            *(language.language for seed in seeds for language in seed.language_requirements),
        ]),
    )


def _add_custom_option(key: str, options: list[str], *, multiple: bool) -> None:
    value = st.session_state[f"{key}_custom"].strip()
    if not value or option_key(value) == option_key(OTHER):
        st.session_state[f"{key}_error"] = "Adj meg egy érvényes, nem üres értéket."
        return

    existing = next((option for option in options if option_key(option) == option_key(value)), None)
    if multiple:
        if existing is not None:
            st.session_state[f"{key}_error"] = f"Ez az érték már szerepel a listában: {existing}."
            return
        st.session_state[key] = [option for option in st.session_state[key] if option != OTHER] + [value]
    else:
        st.session_state[key] = existing or value
    st.session_state.pop(f"{key}_custom", None)


def _custom_input(label: str, key: str, options: list[str], *, multiple: bool) -> None:
    st.text_input(label, key=f"{key}_custom", placeholder="Írd be az új értéket")
    st.button(
        "Hozzáadás", key=f"{key}_add_custom", on_click=_add_custom_option,
        args=(key, options), kwargs={"multiple": multiple},
    )
    error = st.session_state.pop(f"{key}_error", None)
    if error:
        st.error(error)


def select_project_values(label: str, options: list[str], key: str, *, custom_label: str) -> list[str]:
    selected = st.session_state.get(key, [])
    choices = _unique_sorted([*selected, *options])
    values = st.multiselect(
        label, [OTHER, *choices], key=key, placeholder=CHOOSE_MANY,
        on_change="rerun", select_all=False,
    )
    if OTHER in values:
        with st.container(key=f"{key}_entry", gap="xxsmall"):
            _custom_input(custom_label, key, choices, multiple=True)
    return [value for value in values if value != OTHER]


def select_project_language(label: str, options: list[str], key: str) -> str:
    selected = st.session_state.get(key)
    choices = _unique_sorted([selected, *options]) if selected else options
    value = st.selectbox(label, [*choices, OTHER], key=key, index=None, placeholder=CHOOSE_ONE)
    if value == OTHER:
        _custom_input(f"Új érték – {label}", key, choices, multiple=False)
        return ""
    return value or ""
