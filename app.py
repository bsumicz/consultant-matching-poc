from functools import partial
from pathlib import Path

import streamlit as st

from matching.loader import DataLoadError
from matching.profile_store import ProfileStoreError, load_effective_profiles, save_profile
from ui.cv_download import cv_profile_source
from ui.home import render_home
from ui.login import DEMO_PROFILE_ID, render_login
from ui.mentor_page import clear_mentor_session, render_mentor_page
from ui.profile import render_profile
from ui.profile_editor import clear_profile_edit
from ui.project_page import clear_project_session, render_project_page
from ui.shell import render_sidebar


st.set_page_config(
    page_title="matchIT",
    page_icon=":material/search:",
    layout="wide",
    initial_sidebar_state="auto",
)
root = Path(__file__).resolve().parent
st.html(root / "ui" / "styles.css")
seed_path = root / "data" / "profiles.json"
profile_directory = root / ".matchit" / "profiles"

try:
    profiles = load_effective_profiles(seed_path, profile_directory)
except DataLoadError:
    st.error("A demóprofilok betöltése sikertelen.")
    st.stop()
except ProfileStoreError as exc:
    st.error(
        "A helyileg mentett profiladatok nem olvashatók vagy hibásak. "
        "A mentett fájlok a .matchit/profiles mappában találhatók. "
        "Állítsd helyre az érintett fájlt, majd töltsd újra az alkalmazást."
    )
    if exc.path is not None:
        st.code(exc.path.name, language=None)
    st.stop()

profiles_by_id = {profile.id: profile for profile in profiles}
profile = profiles_by_id.get(st.session_state.get(DEMO_PROFILE_ID))
profile_path, project_path, mentor_path = "profil", "projektillesztes", "mentorkereses"

if profile is None:
    st.session_state.pop(DEMO_PROFILE_ID, None)
    clear_profile_edit()
    clear_project_session()
    clear_mentor_session()
    login_page = st.Page(
        lambda: render_login(profiles_by_id),
        title="Demóbelépés",
        default=True,
    )
    def redirect_to_login():
        st.switch_page(login_page)

    guarded_pages = [
        st.Page(redirect_to_login, title="Demóbelépés", url_path=path)
        for path in (profile_path, project_path, mentor_path)
    ]
    st.navigation([login_page, *guarded_pages], position="hidden").run()
    st.stop()

save_demo_profile = partial(save_profile, seed_path, profile_directory)
profile_page = st.Page(
    lambda: render_profile(profile, save_demo_profile),
    title="Saját profil",
    icon=":material/person:",
    url_path=profile_path,
)
project_page = st.Page(
    lambda: render_project_page(
        profiles, root / "data" / "project_requirements.json", root / ".matchit" / "project_requirements"
    ),
    title="Projektillesztés",
    icon=":material/work:",
    url_path=project_path,
)
mentor_page = st.Page(
    lambda: render_mentor_page(
        profile, profiles, root / "data" / "mentoring_requests.json",
        root / ".matchit" / "mentoring_requirements", profile_page,
    ),
    title="Mentorkeresés",
    icon=":material/groups:",
    url_path=mentor_path,
)
home_page = st.Page(
    lambda: render_home(profile, profile_page, project_page, mentor_page),
    title="Kezdőoldal",
    icon=":material/home:",
    default=True,
)
pages = [home_page, profile_page, project_page, mentor_page]
page = st.navigation(pages, position="hidden")
render_sidebar(profile, pages, page)
with cv_profile_source(seed_path, profile_directory):
    page.run()
