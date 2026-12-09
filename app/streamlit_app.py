from pathlib import Path

import streamlit as st

from pipeline_monitor import config

st.set_page_config(
    page_title="Pipeline Run Monitor", page_icon=":material/monitoring:", layout="wide"
)
st.logo(str(Path(__file__).parent / "assets" / "logo.svg"), size="large")

page = st.navigation(
    [
        st.Page("views/overview.py", title="Overview", icon=":material/dashboard:", default=True),
        st.Page("views/runs.py", title="Runs", icon=":material/list_alt:"),
    ]
)

with st.sidebar:
    st.caption(
        "Sample app with fictional data, for testing demos.  \n"
        f":material/database: Backend: **{config.backend()}**  \n"
        f":material/schedule: Clock: {config.now():%d %b %Y, %H:%M} UTC"
    )

page.run()
