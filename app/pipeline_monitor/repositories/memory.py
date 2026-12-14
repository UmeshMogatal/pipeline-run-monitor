"""Memory backend: runs held in a Python list, loaded from the seed CSV.

Used for local work and every test. bootstrap builds a new one for each browser session
(see ui/state.py), so each session and each test starts from the same seed.
"""

import csv
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from pipeline_monitor.domain.models import Run


# CSV cells are always text, and an empty cell means "no value". These turn them back into
# the types the Run model expects.
def _dt(value: str) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def _int(value: str) -> int | None:
    return int(value) if value else None


def _text(value: str) -> str | None:
    return value or None


def load_seed(path: Path) -> list[Run]:
    """Read app/data/runs.csv (written by scripts/generate_seed.py) into Run objects."""
    with path.open(newline="", encoding="utf-8") as f:
        return [
            Run(
                run_id=row["run_id"],
                job_name=row["job_name"],
                started_at=_dt(row["started_at"]),
                status=row["status"],
                finished_at=_dt(row["finished_at"]),
                rows_loaded=_int(row["rows_loaded"]),
                error_message=_text(row["error_message"]),
                triggered_by=row["triggered_by"],
                rerun_of=_text(row["rerun_of"]),
                acknowledged_by=_text(row["acknowledged_by"]),
                acknowledged_at=_dt(row["acknowledged_at"]),
                ack_note=_text(row["ack_note"]),
            )
            for row in csv.DictReader(f)
        ]


class MemoryRunRepository:
    """Holds runs in a Python list. Used locally and in tests; changes are not saved."""

    def __init__(self, runs: list[Run]):
        # A copy, so changes here never leak back into the list the caller passed in.
        self._runs = list(runs)

    @classmethod
    def from_seed(cls, path: Path) -> "MemoryRunRepository":
        return cls(load_seed(path))

    def list_runs(self) -> list[Run]:
        return sorted(self._runs, key=lambda r: r.started_at, reverse=True)

    def add_run(self, run: Run) -> None:
        self._runs.append(run)

    def acknowledge(self, run_id: str, user: str, note: str, at: datetime) -> None:
        # Runs are frozen, so swap in an updated copy of the matching run.
        self._runs = [
            replace(r, acknowledged_by=user, acknowledged_at=at, ack_note=note)
            if r.run_id == run_id
            else r
            for r in self._runs
        ]
