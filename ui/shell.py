from collections.abc import Sequence

import streamlit as st
from streamlit.navigation.page import StreamlitPage

from matching.models import ConsultantProfile
from ui.login import render_logout


def render_sidebar(
    profile: ConsultantProfile,
    pages: Sequence[StreamlitPage],
    current_page: StreamlitPage,
) -> None:
    with st.sidebar, st.container(key="matchit-sidebar"):
        st.html(
            '<div class="matchit-wordmark">match<span>IT</span></div>'
            '<div class="matchit-tagline">People. Skills. Opportunities.</div>'
        )
        with st.container(key="matchit-nav", gap="xxsmall"):
            for page in pages:
                key = "matchit-active-link" if page is current_page else None
                with st.container(key=key):
                    st.page_link(page, label=page.title, icon=page.icon, width="stretch")

        with st.container(key="matchit-account"):
            st.caption("Demóprofil")
            st.text(profile.name)
            render_logout(pages[0])
