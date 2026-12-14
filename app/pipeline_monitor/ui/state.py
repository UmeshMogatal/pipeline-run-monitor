"""Per-viewer state shared by the pages.

st.session_state is a dictionary that belongs to one browser session and survives the
reruns of the page script. Anything that must outlive a single run (the service, a message
to show after an action, a drill-down request) is kept here under a private key.
"""

import streamlit as st

from pipeline_monitor import config
from pipeline_monitor.bootstrap import build_service
from pipeline_monitor.services.run_service import RunService

# Leading underscore: internal keys, so they never clash with a widget key.
_SERVICE_KEY = "_run_service"
_FLASH_KEY = "_flash"


def get_service() -> RunService:
    """One service per browser session. With the memory backend this also gives every
    session, and every test, its own fresh copy of the seed data."""
    if _SERVICE_KEY not in st.session_state:
        st.session_state[_SERVICE_KEY] = build_service()
    return st.session_state[_SERVICE_KEY]


def _user_attr(name: str) -> str | None:
    # st.user can raise or lack the attribute outside Snowflake, so treat any failure as None.
    try:
        return getattr(st.user, name, None)
    except Exception:
        return None


def current_user() -> str:
    """The signed-in Snowflake user. Outside Snowflake: APP_USER, then any email
    Streamlit reports, then a fixed local stand-in."""
    return (
        _user_attr("user_name")
        or config.local_user_override()
        or _user_attr("email")
        or config.LOCAL_USER
    )


# Drill-down from the Overview to the Runs page.
_RUNS_PRESET_KEY = "_runs_preset"
RUNS_PAGE = "views/runs.py"


def open_runs_page(
    *, jobs: list[str] | None = None, statuses: list[str] | None = None, run_id: str | None = None
) -> None:
    """Drill down to the Runs page with its filters set, or with a failed run chosen.

    The page reads these with take_runs_preset() before it draws its widgets, because a
    widget's value can only be set through session state before the widget exists.
    """
    st.session_state[_RUNS_PRESET_KEY] = {
        "jobs": list(jobs or []),
        "statuses": list(statuses or []),
        "run_id": run_id,
    }
    st.switch_page(RUNS_PAGE)


def take_runs_preset() -> dict | None:
    """The drill-down another page asked for, once. None when the page was opened directly."""
    return st.session_state.pop(_RUNS_PRESET_KEY, None)


def flash(kind: str, message: str) -> None:
    """Queue a message for the page to show when it redraws.

    Actions run in on_click callbacks, which Streamlit calls before it reruns the page
    script. The callback stores its result here, and show_flash() draws it during the rerun,
    so the message appears together with the updated data.
    """
    st.session_state[_FLASH_KEY] = (kind, message)


def show_flash() -> None:
    """Show the queued message, if any, once. pop() removes it so it does not reappear."""
    item = st.session_state.pop(_FLASH_KEY, None)
    if item is None:
        return
    kind, message = item
    if kind == "success":
        st.success(message)
    else:
        st.error(message)
