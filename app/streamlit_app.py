from pathlib import Path

import streamlit as st

st.set_page_config(
    page_title="Pipeline Run Monitor", page_icon=":material/monitoring:", layout="wide"
)
st.logo(str(Path(__file__).parent / "assets" / "logo.svg"), size="large")

page = st.navigation(
    {
        "Monitor": [
            st.Page(
                "views/overview.py", title="Overview", icon=":material/dashboard:", default=True
            ),
            st.Page("views/runs.py", title="Runs", icon=":material/list_alt:"),
        ]
    }
)

page.run()
