"""Entry point: the file Streamlit in Snowflake runs, and the one the tests open.

Streamlit runs this script from top to bottom every time the user interacts with the app.
It sets up the page and the navigation, then hands over to whichever page is selected.
"""

from pathlib import Path

import streamlit as st

# Must be the first Streamlit call of each run. "wide" lets the tables use the full screen.
st.set_page_config(
    page_title="Pipeline Run Monitor", page_icon=":material/monitoring:", layout="wide"
)
# Built from this file's location so it works whatever folder the app is started from.
st.logo(str(Path(__file__).parent / "assets" / "logo.svg"), size="large")

# Each page is its own script under views/. st.navigation draws the sidebar menu and
# returns the page the user picked (Overview unless they chose otherwise).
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

# Run the chosen page's script. AppTest and Playwright both go through this line too.
page.run()
