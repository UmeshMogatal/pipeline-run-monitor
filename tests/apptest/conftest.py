import pytest
from streamlit.testing.v1 import AppTest

from tests.conftest import APP_FILE


def open_page(page: str | None = None) -> AppTest:
    """Run the app the way Snowflake does (through streamlit_app.py) and open a page."""
    at = AppTest.from_file(str(APP_FILE), default_timeout=30)
    if page:
        at.switch_page(page)
    return at.run()


@pytest.fixture
def overview() -> AppTest:
    return open_page()


@pytest.fixture
def runs_page() -> AppTest:
    return open_page("views/runs.py")
