import streamlit as st


def render_matching_header(icon: str, section: str, title: str, subtitle: str) -> None:
    with st.container(key="matchit-matching-header", gap="small"):
        st.badge(section, icon=icon, color="blue")
        st.title(title)
        st.write(subtitle)
