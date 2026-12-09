"""Runtime settings, read from environment variables each time they are needed.

APP_BACKEND  'memory' or 'snowflake'. Defaults to 'snowflake' inside Streamlit in
             Snowflake and to 'memory' everywhere else.
APP_NOW      ISO timestamp to pin the app clock, e.g. '2026-01-15T09:00:00'.
APP_USER     User name to record locally, where there is no Snowflake sign-in.
"""

import os
from datetime import UTC, datetime
from pathlib import Path

MEMORY = "memory"
SNOWFLAKE = "snowflake"

SEED_FILE = Path(__file__).resolve().parent.parent / "data" / "runs.csv"
# The seed data was generated relative to this moment, so the memory backend uses it as
# "now". The numbers on screen are then the same on every machine and in every test run.
SEED_NOW = datetime(2026, 1, 15, 9, 0)
LOCAL_USER = "local.developer"


def active_session():
    """The Snowpark session Streamlit in Snowflake provides, or None outside Snowflake."""
    try:
        from snowflake.snowpark.context import get_active_session

        return get_active_session()
    except Exception:
        return None


def backend() -> str:
    chosen = os.environ.get("APP_BACKEND", "").strip().lower()
    if chosen in (MEMORY, SNOWFLAKE):
        return chosen
    if chosen:
        raise ValueError(f"APP_BACKEND must be '{MEMORY}' or '{SNOWFLAKE}', not '{chosen}'.")
    return SNOWFLAKE if active_session() is not None else MEMORY


def now() -> datetime:
    pinned = os.environ.get("APP_NOW", "").strip()
    if pinned:
        return datetime.fromisoformat(pinned)
    if backend() == MEMORY:
        return SEED_NOW
    return datetime.now(UTC).replace(tzinfo=None)


def local_user_override() -> str | None:
    return os.environ.get("APP_USER", "").strip() or None
