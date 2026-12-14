"""Small display helpers shared by the pages."""

import streamlit as st

from pipeline_monitor.domain.models import FAILED, QUEUED, RUNNING, SUCCEEDED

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
    if days == 0:
        return "today"
    return "1 day ago" if days == 1 else f"{days} days ago"


def status_badge(status: str) -> None:
    color, icon = STATUS_STYLE.get(status, ("gray", None))
    st.badge(status.capitalize(), icon=icon, color=color)


def page_header(title: str, caption: str) -> None:
    st.title(title, anchor=False)
    st.caption(caption)


def style_status(frame, column: str = "status"):
    """A pandas Styler that colours the status column. Display only."""
    return frame.style.map(
        lambda v: f"color: {STATUS_TEXT_COLOR.get(v, 'inherit')}; font-weight: 600",
        subset=[column],
    )
