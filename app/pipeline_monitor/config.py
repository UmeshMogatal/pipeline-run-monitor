"""Runtime settings, read from environment variables each time they are needed.

APP_BACKEND  'memory' or 'snowflake'. Defaults to 'snowflake' inside Streamlit in
             Snowflake and to 'memory' everywhere else.
APP_NOW      ISO timestamp to pin the app clock, e.g. '2026-01-15T09:00:00'.
APP_USER     User name to record locally, where there is no Snowflake sign-in.

The tests set all three (see tests/conftest.py), so every test sees the same data, the same
"now" and the same user, and none of them can reach Snowflake by accident. Reading them on
each call, rather than once at import, is what lets a test change one with monkeypatch.
"""

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

MEMORY = "memory"
SNOWFLAKE = "snowflake"

SEED_FILE = Path(__file__).resolve().parent.parent / "data" / "runs.csv"
# The seed data was generated relative to this moment, so the memory backend uses it as
# "now". The numbers on screen are then the same on every machine and in every test run.
SEED_NOW = datetime(2026, 1, 15, 9, 0)
LOCAL_USER = "local.developer"

# Times are stored in UTC and shown in India Standard Time, which also decides where a day
# starts on the charts. IST has no daylight saving, so a fixed offset is enough and needs no
# timezone database (the warehouse runtime may not have one).
DISPLAY_TZ = "IST"
DISPLAY_OFFSET = timedelta(hours=5, minutes=30)


def active_session():
    """The Snowpark session Streamlit in Snowflake provides, or None outside Snowflake."""
    try:
        from snowflake.snowpark.context import get_active_session

        return get_active_session()
    except Exception:
        return None


def local_connection_params() -> dict:
    """Connection settings from [connections.snowflake] in .streamlit/secrets.toml.

    Only used when running locally against Snowflake; inside Streamlit in Snowflake the
    session is provided and this is not called.
    """
    import streamlit as st

    try:
        params = dict(st.secrets["connections"]["snowflake"])
    except (KeyError, FileNotFoundError):
        raise RuntimeError(
            "No Snowflake credentials found. Copy app/.streamlit/secrets.toml.example to "
            "app/.streamlit/secrets.toml and fill it in."
        ) from None
    missing = [k for k in ("account", "user", "token") if not params.get(k)]
    if missing:
        raise RuntimeError(f"secrets.toml is missing values for: {', '.join(missing)}.")
    return params


def backend() -> str:
    """'memory' or 'snowflake': APP_BACKEND if set, otherwise whichever fits where we run."""
    chosen = os.environ.get("APP_BACKEND", "").strip().lower()
    if chosen in (MEMORY, SNOWFLAKE):
        return chosen
    if chosen:
        raise ValueError(f"APP_BACKEND must be '{MEMORY}' or '{SNOWFLAKE}', not '{chosen}'.")
    return SNOWFLAKE if active_session() is not None else MEMORY


def now() -> datetime:
    """The app's clock, as naive UTC. Pinned by APP_NOW in tests, so dates never drift."""
    pinned = os.environ.get("APP_NOW", "").strip()
    if pinned:
        return datetime.fromisoformat(pinned)
    if backend() == MEMORY:
        return SEED_NOW
    return datetime.now(UTC).replace(tzinfo=None)


def local_user_override() -> str | None:
    """APP_USER, or None when it is unset or blank."""
    return os.environ.get("APP_USER", "").strip() or None
