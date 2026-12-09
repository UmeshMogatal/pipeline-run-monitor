from datetime import datetime
from pathlib import Path

import pytest

from pipeline_monitor.domain.models import FAILED, SUCCEEDED, Run
from pipeline_monitor.repositories.memory import MemoryRunRepository
from pipeline_monitor.services.run_service import RunService

ROOT = Path(__file__).resolve().parent.parent
APP_FILE = ROOT / "app" / "streamlit_app.py"
NOW = datetime(2026, 1, 15, 9, 0)


@pytest.fixture(autouse=True)
def memory_backend(monkeypatch):
    """Every test runs on the in-memory seed data with a pinned clock, never Snowflake."""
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
    runs = [
        make_run("run-1", FAILED),
        make_run("run-2", SUCCEEDED),
    ]
    ids = iter(f"new-{i}" for i in range(1, 100))
    return RunService(MemoryRunRepository(runs), clock=lambda: NOW, new_run_id=lambda: next(ids))
