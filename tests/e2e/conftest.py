"""Start the real app with `streamlit run` once per test session, on the memory backend.

Playwright then drives it in a real browser. Every browser test opens a new page, which
is a new Streamlit session, so each test starts from the same seed data.
"""

import os
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

from tests.conftest import APP_FILE, NOW

STARTUP_TIMEOUT_SECONDS = 60


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_until_healthy(url: str, process: subprocess.Popen) -> None:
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


@pytest.fixture(scope="session")
def app_url():
    port = _free_port()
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
            "--server.headless",
            "true",
        ],
        # Run from app/ so Streamlit picks up app/.streamlit/config.toml (the theme).
        cwd=APP_FILE.parent,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}"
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
