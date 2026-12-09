from collections.abc import Mapping

import streamlit as st
from streamlit.navigation.page import StreamlitPage

from matching.models import ConsultantProfile
from ui.profile_editor import clear_profile_edit


DEMO_PROFILE_ID = "demo_profile_id"
PROFILE_CHOICE = "demo_profile_choice"


def render_login(profiles: Mapping[str, ConsultantProfile]) -> None:
    with st.container(
        key="matchit-login",
        horizontal=True,
        horizontal_alignment="center",
        vertical_alignment="center",
    ):
        with st.container(key="matchit-login-card", width=460, border=True):
            st.html(
                '<div class="matchit-wordmark">match<span>IT</span></div>'
                '<div class="matchit-tagline">People. Skills. Opportunities.</div>'
            )
            st.title("Üdv a matchIT-ben!")
            st.write("Válassz egy demóprofilt a belépéshez.")
            if not profiles:
                st.warning("Jelenleg nincs választható demóprofil.")
                return

            selected_id = st.selectbox(
                "Demóprofil",
                options=list(profiles),
                format_func=lambda profile_id: f"{profiles[profile_id].name} ({profile_id})",
                index=None,
                placeholder="Válassz egy profilt",
                key=PROFILE_CHOICE,
            )
            if st.button("Belépés", type="primary", width="stretch", disabled=selected_id is None):
                st.session_state[DEMO_PROFILE_ID] = selected_id
                st.rerun()
            st.caption("Demóbelépés. A profil kiválasztásához nincs szükség hitelesítésre.")


def render_logout(home_page: StreamlitPage) -> None:
    if st.button("Kijelentkezés", icon=":material/logout:", width="stretch"):
        st.session_state.pop(DEMO_PROFILE_ID, None)
        st.session_state.pop(PROFILE_CHOICE, None)
        clear_profile_edit()
        st.switch_page(home_page)
