import streamlit as st
from ui.theme import CSS
from vues.pages import PAGES, data

st.set_page_config(page_title="NÉRÉIDE · Aide à la décision maritime", page_icon="⚓", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)
pages = [st.Page(f, title=t, url_path=f.__name__, default=i == 0) for i, (f, t) in enumerate(PAGES)]
st.session_state["cockpit"] = pages[1]
page = st.navigation(pages)
d = data()
st.sidebar.caption(f"Source active : {d['source']}")
if d["warning"]:
    st.sidebar.warning(d["warning"])
page.run()
