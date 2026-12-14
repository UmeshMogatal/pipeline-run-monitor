"""Small display helpers shared by the pages.

Display only: they decide how something looks, never what it means. Anything that decides
which runs count as what belongs in domain/rules.py instead.
"""

import streamlit as st

from pipeline_monitor.domain.models import FAILED, QUEUED, RUNNING, SUCCEEDED

# Badge colour and Material icon for each status.
STATUS_STYLE = {
    SUCCEEDED: ("green", ":material/check_circle:"),
    FAILED: ("red", ":material/error:"),
    RUNNING: ("blue", ":material/progress_activity:"),
    QUEUED: ("gray", ":material/schedule:"),
}

# Text colours for the status column in tables, matching the theme palette.
STATUS_TEXT_COLOR = {
    SUCCEEDED: "#3D7A1F",
    FAILED: "#D92D43",
    RUNNING: "#4B2EB6",
    QUEUED: "#5D6471",
}


# Chart colours by status. Successful runs are a quiet grey so that failures stand out.
STATUS_CHART_COLOR = {
    SUCCEEDED: "#C3C8D1",
    FAILED: "#D92D43",
    RUNNING: "#4B2EB6",
    QUEUED: "#5D6471",
}


def days_label(days: int) -> str:
    """'today', '1 day ago' or 'N days ago'."""
    if days == 0:
        return "today"
    return "1 day ago" if days == 1 else f"{days} days ago"


def status_badge(status: str) -> None:
    """A coloured badge for a run status, grey for anything unknown."""
    color, icon = STATUS_STYLE.get(status, ("gray", None))
    st.badge(status.capitalize(), icon=icon, color=color)


def page_header(title: str, caption: str) -> None:
    # anchor=False drops the link icon Streamlit adds next to headings.
    st.title(title, anchor=False)
    st.caption(caption)


def style_status(frame, column: str = "status"):
    """A pandas Styler that colours the status column. Display only."""
    return frame.style.map(
        lambda v: f"color: {STATUS_TEXT_COLOR.get(v, 'inherit')}; font-weight: 600",
        subset=[column],
    )
