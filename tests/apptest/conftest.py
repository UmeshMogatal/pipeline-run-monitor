"""Fixtures for the AppTest layer.

AppTest runs the app script inside the test process, with no browser and no server. Each
fixture call starts a fresh app session, so each test gets its own copy of the seed data.
"""

import pytest
from streamlit.testing.v1 import AppTest

from tests.conftest import APP_FILE


def open_page(page: str | None = None) -> AppTest:
    """Run the app the way Snowflake does (through streamlit_app.py) and open a page."""
    # default_timeout is per run, in seconds. The first run imports pandas and Altair, so
    # the 3 s default can be too short on a slow machine.
    at = AppTest.from_file(str(APP_FILE), default_timeout=30)
    # switch_page only chooses the page. Nothing runs until .run(), which executes the script
    # once and fills `at` with the elements it drew.
    if page:
        at.switch_page(page)
    return at.run()


@pytest.fixture
def overview() -> AppTest:
    """The app opened on its default page, the Overview, after one run."""
    return open_page()


@pytest.fixture
def runs_page() -> AppTest:
    """The app opened on the Runs page, after one run."""
    return open_page("views/runs.py")
