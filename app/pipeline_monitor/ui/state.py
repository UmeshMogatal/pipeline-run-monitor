"""Per-viewer state shared by the pages."""

import streamlit as st

from pipeline_monitor import config
from pipeline_monitor.bootstrap import build_service
from pipeline_monitor.services.run_service import RunService

_SERVICE_KEY = "_run_service"
_FLASH_KEY = "_flash"


def get_service() -> RunService:
    """One service per browser session. With the memory backend this also gives every
    session, and every test, its own fresh copy of the seed data."""
    if _SERVICE_KEY not in st.session_state:
        st.session_state[_SERVICE_KEY] = build_service()
    return st.session_state[_SERVICE_KEY]


def _user_attr(name: str) -> str | None:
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


def flash(kind: str, message: str) -> None:
    """Queue a message for the next run. Callbacks run before the page redraws."""
    st.session_state[_FLASH_KEY] = (kind, message)


def show_flash() -> None:
    item = st.session_state.pop(_FLASH_KEY, None)
    if item is None:
        return
    kind, message = item
    if kind == "success":
        st.success(message)
    else:
        st.error(message)
