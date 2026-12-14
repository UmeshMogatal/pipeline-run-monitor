"""Start the real app with `streamlit run` once per test session, on the memory backend.

Playwright then drives it in a real browser. Every browser test opens a new page, which
is a new Streamlit session, so each test starts from the same seed data.

Why a separate process: a browser needs a real web server to talk to, the same one a user
would reach. AppTest skips the server, so it cannot show layout, downloads or clicks. A
side effect is that coverage does not measure the app code these tests run, and the
environment variables must be passed to the process, because the autouse fixture in
tests/conftest.py only changes this test process.
"""

import os
import socket
import subprocess
import sys
import time
import urllib.request

import pytest
from playwright.sync_api import expect

from tests.conftest import APP_FILE, NOW

STARTUP_TIMEOUT_SECONDS = 60

# How long every expect(...) keeps retrying before it fails. Playwright's default is 5 s, but
# the first page of a session can take longer while Streamlit warms up on a busy laptop or CI
# runner. 10 s removes those false failures and still fails fast on a real bug.
expect.set_options(timeout=10_000)


def _free_port() -> int:
    """A port nobody is using, so the tests never clash with a Streamlit you already run."""
    # Binding to port 0 asks the operating system to pick a free port.
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_until_healthy(url: str, process: subprocess.Popen) -> None:
    """Poll Streamlit's health endpoint until it answers, or fail with a clear message."""
    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("Streamlit exited before it was ready.")
        try:
            with urllib.request.urlopen(f"{url}/_stcore/health", timeout=2) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(0.5)
    raise RuntimeError(f"Streamlit was not healthy after {STARTUP_TIMEOUT_SECONDS}s.")


# scope="session": the server starts once for the whole run, not once per test, because
# starting Streamlit takes several seconds.
@pytest.fixture(scope="session")
def app_url():
    """Start `streamlit run` in the background and yield its URL. Stopped after the run."""
    port = _free_port()
    # The same settings as tests/conftest.py, passed to the server process. The user is
    # e2e.user here, which test_journey.py checks in the downloaded CSV.
    env = {
        **os.environ,
        "APP_BACKEND": "memory",
        "APP_NOW": NOW.isoformat(),
        "APP_USER": "e2e.user",
    }
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            APP_FILE.name,
            "--server.port",
            str(port),
            # Headless: do not open a browser tab or ask for an email on first run.
            "--server.headless",
            "true",
        ],
        # Run from app/ so Streamlit picks up app/.streamlit/config.toml (the theme).
        cwd=APP_FILE.parent,
        env=env,
        # Discard the server's log output so it does not mix with pytest's.
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}"
    # finally makes sure the server is stopped even if startup or a test fails.
    try:
        _wait_until_healthy(url, process)
        yield url
    finally:
        process.terminate()
        process.wait(timeout=10)


@pytest.fixture(scope="session")
def base_url(app_url):
    """pytest-playwright uses this, so tests can call page.goto("/")."""
    return app_url
