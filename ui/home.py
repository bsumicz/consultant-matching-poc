import streamlit as st
from streamlit.navigation.page import StreamlitPage

from matching.models import ConsultantProfile


def render_home(
    profile: ConsultantProfile,
    profile_page: StreamlitPage,
    project_page: StreamlitPage,
    mentor_page: StreamlitPage,
) -> None:
    given_name = profile.name.rsplit(maxsplit=1)[-1]
    with st.container(key="matchit-home-hero", gap="small"):
        st.text(f"Szia, {given_name}!")
        st.title("Találd meg a megfelelő szakembert.")
        st.write("Intelligens, átlátható illesztés projektekhez és mentorálási igényekhez.")

    cards = (
        (
            profile_page,
            "Tekintsd meg szakmai tapasztalatodat és kompetenciáidat.",
            "Profilom megnyitása",
        ),
        (
            project_page,
            "Találd meg a megfelelő csapattagot a projektedhez.",
            "Projektillesztés indítása",
        ),
        (
            mentor_page,
            "Találd meg a fejlődési célokhoz legjobban illeszkedő mentort.",
            "Mentorkeresés indítása",
        ),
    )
    with st.container(key="matchit-home-cards", horizontal=True, gap="medium"):
        for page, description, action in cards:
            with st.container(key=f"matchit-feature-{page.url_path}", border=True, width=300):
                with st.container(key=f"matchit-icon-{page.url_path}"):
                    st.markdown(page.icon)
                st.subheader(page.title)
                st.write(description)
                if st.button(
                    action,
                    type="secondary" if page is profile_page else "primary",
                    icon=":material/arrow_forward:",
                    width="stretch",
                ):
                    st.switch_page(page)

    st.caption(
        "Az illesztési eredmények a döntést támogatják. "
        "A munkatársak teljesítményértékelése külön folyamat."
    )
