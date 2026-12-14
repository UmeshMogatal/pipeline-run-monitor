"""Shared fixtures and helpers for every test layer.

pytest loads a conftest.py automatically for all tests in its folder and below, so the
autouse fixture here applies to unit, AppTest, e2e and integration tests alike without any
test asking for it. Subfolders add their own conftest.py for layer-specific fixtures.
"""

from datetime import datetime
from pathlib import Path

import pytest

from pipeline_monitor.domain.models import FAILED, SUCCEEDED, Run
from pipeline_monitor.repositories.memory import MemoryRunRepository
from pipeline_monitor.services.run_service import RunService

ROOT = Path(__file__).resolve().parent.parent
# The same entry point Snowflake runs. AppTest and the e2e server both start from it.
APP_FILE = ROOT / "app" / "streamlit_app.py"
# The pinned "now" for every test: the moment the seed data was generated around
# (config.SEED_NOW). Without it, "the last 7 days" would move every day and the expected
# numbers would drift.
NOW = datetime(2026, 1, 15, 9, 0)


@pytest.fixture(autouse=True)
def memory_backend(monkeypatch):
    """Every test runs on the in-memory seed data with a pinned clock, never Snowflake.

    autouse=True applies it to every test. monkeypatch undoes the changes after each test.
    APP_BACKEND=memory: data comes from app/data/runs.csv, so no test can reach Snowflake.
    APP_NOW: the app clock is fixed, so date windows and "days ago" never change.
    APP_USER: actions are recorded as test.user, which tests can assert on.
    """
    monkeypatch.setenv("APP_BACKEND", "memory")
    monkeypatch.setenv("APP_NOW", NOW.isoformat())
    monkeypatch.setenv("APP_USER", "test.user")


def make_run(run_id="run-1", status=FAILED, **overrides) -> Run:
    """A run with sensible defaults, so each test only states what it cares about."""
    values = {
        "run_id": run_id,
        "job_name": "ingest_orders",
        "started_at": datetime(2026, 1, 14, 2, 0),
        "finished_at": datetime(2026, 1, 14, 2, 10),
        "status": status,
        "rows_loaded": 0 if status == FAILED else 100,
        "error_message": "Boom" if status == FAILED else None,
    }
    values.update(overrides)
    return Run(**values)


@pytest.fixture
def service() -> RunService:
    """A RunService on two hand-made runs, with a fixed clock and predictable new run ids.

    Unit tests use this instead of the seed, so each test sees exactly the data it needs
    and can assert on new-1, new-2 and so on rather than random ids.
    """
    runs = [
        make_run("run-1", FAILED),
        make_run("run-2", SUCCEEDED),
    ]
    ids = iter(f"new-{i}" for i in range(1, 100))
    return RunService(MemoryRunRepository(runs), clock=lambda: NOW, new_run_id=lambda: next(ids))
