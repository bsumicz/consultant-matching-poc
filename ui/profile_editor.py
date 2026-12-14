from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from uuid import uuid4

import streamlit as st
from pydantic import ValidationError

from matching.loader import DataLoadError
from matching.mentor_scoring import FREQUENCY_RANK
from matching.models import ConsultantProfile
from matching.profile_store import (
    ProfileCompatibilityError,
    ProfileConflictError,
    ProfileStoreError,
    profile_payload,
)
from matching.project_scoring import GRADE_RANK, LANGUAGE_LEVEL_RANK


EDIT_SESSION = "profile_edit_session"
SAVE_NOTICE = "profile_save_notice"
SaveProfile = Callable[[ConsultantProfile, dict], ConsultantProfile]
CURRENT_YEAR = date.today().year

TEXT_LISTS = {
    "industry_experience": "Iparági tapasztalat",
    "tools": "Eszközök",
    "interests": "Érdeklődési kör",
    "hobbies": "Hobbi és szabadidő",
}
COLLECTIONS = {
    "skills": ("Kompetenciák", {"name": ("Megnevezés", ""), "level": ("Szint", 1)}),
    "languages": (
        "Nyelvtudás",
        {
            "language": ("Nyelv", ""),
            "level": ("Nyelvi szint", "A1"),
            "certificate": ("Nyelvvizsga", ""),
            "certificate_type": ("Nyelvvizsga típusa", ""),
        },
    ),
    "professional_experience": (
        "Projekttapasztalat",
        {
            "project": ("Projekt", ""),
            "role": ("Szerep", ""),
            "industry": ("Iparág", ""),
            "year": ("Év", CURRENT_YEAR),
        },
    ),
    "employment": (
        "Munkahelyek",
        {
            "employer": ("Munkahely", ""),
            "position": ("Pozíció", ""),
            "start_year": ("Kezdő év", CURRENT_YEAR),
            "end_year": ("Befejezés éve", CURRENT_YEAR),
        },
    ),
    "education": (
        "Tanulmányok",
        {
            "institution": ("Intézmény", ""),
            "program": ("Képzés", ""),
            "start_year": ("Kezdő év", CURRENT_YEAR),
            "end_year": ("Befejezés éve", CURRENT_YEAR),
        },
    ),
}


@dataclass
class ProfileEdit:
    baseline: ConsultantProfile
    draft: dict
    widget_prefix: str


def start_profile_edit(profile: ConsultantProfile) -> None:
    draft = profile_payload(profile)
    del draft["id"]
    st.session_state[EDIT_SESSION] = ProfileEdit(profile, draft, uuid4().hex)


def clear_profile_edit() -> None:
    st.session_state.pop(EDIT_SESSION, None)
    st.session_state.pop(SAVE_NOTICE, None)


def _edit_row_field(
    collection: str, field: str, label: str, value: str | int | None, key: str
) -> str | int | None:
    if collection == "skills" and field == "level":
        return st.number_input(label, min_value=1, max_value=5, value=int(value), key=key)
    if collection == "languages" and field == "level":
        options = tuple(dict.fromkeys((*LANGUAGE_LEVEL_RANK, value)))
        return st.selectbox(label, options, index=options.index(value), key=key)
    if collection in ("employment", "education") and field == "end_year":
        ongoing_label = "Jelenleg is itt dolgozom" if collection == "employment" else "Jelenleg is itt tanulok"
        ongoing = st.checkbox(
            ongoing_label, value=value == "jelenleg", key=f"{key}_ongoing"
        )
        if ongoing:
            return "jelenleg"
        if value == "jelenleg":
            value = CURRENT_YEAR if collection == "employment" else None
    if isinstance(value, int) or value is None:
        return st.number_input(label, value=value, step=1, key=key)
    return st.text_input(label, value=value, key=key)


def _edit_collection(
    field: str,
    rows: list[dict],
    prefix: str,
) -> tuple[list[dict], bool]:
    title, fields = COLLECTIONS[field]
    result = []
    changed = False
    with st.expander(title, key=f"profile_edit_{field}"):
        for index, row in enumerate(rows):
            row_key = f"{prefix}_{field}_{index}"
            with st.container(border=True):
                left, right = st.columns(2)
                edited = row.copy()
                for column_index, (key, (label, _)) in enumerate(fields.items()):
                    with (left, right)[column_index % 2]:
                        edited[key] = _edit_row_field(field, key, label, row[key], f"{row_key}_{key}")
                if st.button(f"{index + 1}. sor eltávolítása", key=f"{row_key}_remove"):
                    changed = True
                else:
                    result.append(edited)
        if st.button("Új sor hozzáadása", key=f"{prefix}_{field}_add"):
            result.append({key: default for key, (_, default) in fields.items()})
            changed = True
    return result, changed


def render_profile_editor(edit: ProfileEdit, save: SaveProfile) -> None:
    draft = edit.draft
    prefix = edit.widget_prefix
    with st.container(key="matchit-profile-editor", border=True):
        st.subheader("Alapadatok")
        left, right = st.columns(2)
        with left:
            name = st.text_input(
                "Profilnév (álnév)",
                draft["name"],
                help="Csak szintetikus vagy ellenőrzött, álnevesített adatot adj meg.",
                key=f"{prefix}_name",
            )
            position = st.text_input("Pozíció", draft["position"], key=f"{prefix}_position")
        with right:
            grades = tuple(dict.fromkeys((*GRADE_RANK, draft["grade"])))
            grade = st.selectbox(
                "Szenioritási szint", grades, index=grades.index(draft["grade"]), key=f"{prefix}_grade"
            )
            center = st.text_input(
                "Kompetenciaközpont", draft["competence_center"], key=f"{prefix}_center"
            )

    with st.expander("Iparágak, eszközök és érdeklődés"):
        st.caption("Soronként egy értéket adj meg. Egy sor törlésével eltávolíthatod az értéket.")
        text_lists = {
            field: st.text_area(label, "\n".join(draft[field]), key=f"{prefix}_{field}").splitlines()
            for field, label in TEXT_LISTS.items()
        }

    collections = {}
    structure_changed = False
    for field in COLLECTIONS:
        collections[field], changed = _edit_collection(field, draft[field], prefix)
        structure_changed |= changed

    with st.expander("Mentorálás"):
        available = st.checkbox(
            "Mentorálást vállalok", draft["mentor_available"] == "igen", key=f"{prefix}_available"
        )
        frequency = None
        if available:
            frequencies = tuple(dict.fromkeys((None, *FREQUENCY_RANK, draft["mentoring_frequency"])))
            frequency = st.selectbox(
                "Gyakoriság",
                frequencies,
                index=frequencies.index(draft["mentoring_frequency"]),
                format_func=lambda value: value or "Válassz gyakoriságot",
                key=f"{prefix}_frequency",
            )

    edit.draft = {
        "name": name,
        "position": position,
        "grade": grade,
        "competence_center": center,
        "mentor_available": "igen" if available else "nem",
        "mentoring_frequency": frequency,
        **{field: [value for value in values if value.strip()] for field, values in text_lists.items()},
        **collections,
    }
    if structure_changed:
        edit.widget_prefix = uuid4().hex
        st.rerun()

    with st.container(horizontal=True):
        save_clicked = st.button("Módosítások mentése", type="primary", icon=":material/save:")
        if st.button("Mégse"):
            clear_profile_edit()
            st.rerun()
    if save_clicked:
        _save_edit(edit, save)


def _save_edit(edit: ProfileEdit, save: SaveProfile) -> None:
    required = {"name": "Profilnév", "position": "Pozíció", "competence_center": "Kompetenciaközpont"}
    for field, label in required.items():
        if not edit.draft[field].strip():
            st.error(f"A következő mező kitöltése kötelező – {label}.")
            return
    if edit.draft["mentor_available"] == "igen" and not edit.draft["mentoring_frequency"]:
        st.error("A mentorálás vállalásakor válassz gyakoriságot.")
        return
    try:
        save(edit.baseline, edit.draft)
    except ProfileCompatibilityError as exc:
        st.error(str(exc))
    except ValidationError as exc:
        for error in exc.errors(include_url=False, include_context=False, include_input=False):
            field, *location = error["loc"] or ("",)
            section = next(
                (
                    title
                    for key, (title, _) in COLLECTIONS.items()
                    if field in (key, ConsultantProfile.model_fields[key].alias)
                ),
                "Profiladatok",
            )
            row = f" · {location[0] + 1}. sor" if location and isinstance(location[0], int) else ""
            st.error(f"{section}{row} – ellenőrizd a megadott értékeket.")
    except ProfileConflictError:
        st.error(
            "Egy másik munkamenet módosította a profilt. "
            "Válaszd a Mégse gombot, majd nyisd meg újra a szerkesztőt."
        )
    except (DataLoadError, ProfileStoreError):
        st.error("A mentés sikertelen. A szerkesztett adatok a munkamenetben megmaradtak.")
    else:
        clear_profile_edit()
        st.session_state[SAVE_NOTICE] = edit.baseline.id
        st.rerun()
