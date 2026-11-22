import streamlit as st


def render_mentor_page() -> None:
    render_matching_header(
        ":material/groups:",
        "Mentorkeresés",
        "Ki segíthet a fejlődésedben?",
        "Találd meg a fejlődési céljaidhoz legjobban illeszkedő mentort.",
    )
    with st.container(key="matchit-mentor-placeholder", border=True):
        st.subheader("Mentorajánlások")
        st.write(
            "A mentorálási igények megadása és a mentorajánlás "
            "a következő fejlesztési szakaszban lesz elérhető."
        )


def render_matching_header(icon: str, section: str, title: str, subtitle: str) -> None:
    with st.container(key="matchit-matching-header", gap="small"):
        st.badge(section, icon=icon, color="blue")
        st.title(title)
        st.write(subtitle)
