"""Pure business rules: no Streamlit, no Snowflake, so they unit-test in milliseconds."""

import os
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import date, datetime, timedelta

from pipeline_monitor.domain.models import (
    ACTIVE_STATUSES,
    FAILED,
    FINISHED_STATUSES,
    SUCCEEDED,
    Run,
)

MAX_NOTE_LENGTH = 500


def duration_minutes(run: Run) -> float | None:
    """Minutes from start to finish, or None while the run has not finished."""
    if run.finished_at is None:
        return None
    return round((run.finished_at - run.started_at).total_seconds() / 60, 1)


def success_rate(runs: Iterable[Run]) -> float | None:
    """Share of finished runs that succeeded. Queued and running runs are ignored."""
    finished = [r for r in runs if r.status in FINISHED_STATUSES]
    if not finished:
        return None
    return sum(r.status == SUCCEEDED for r in finished) / len(finished)


def average_duration(runs: Iterable[Run]) -> float | None:
    durations = [d for d in (duration_minutes(r) for r in runs) if d is not None]
    if not durations:
        return None
    return round(sum(durations) / len(durations), 1)


def runs_since(runs: Iterable[Run], since: datetime) -> list[Run]:
    return [r for r in runs if r.started_at >= since]


def runs_between(runs: Iterable[Run], start: date, end: date) -> list[Run]:
    """Runs that started on a day from start to end inclusive."""
    return [r for r in runs if start <= r.started_at.date() <= end]


def window_bounds(today: date, days: int) -> tuple[date, date, date, date]:
    """(start, end) of the last `days` days up to today, then the same span before it."""
    start = today - timedelta(days=days - 1)
    prev_end = start - timedelta(days=1)
    return start, today, prev_end - timedelta(days=days - 1), prev_end


def filter_runs(
    runs: Iterable[Run],
    jobs: Sequence[str] | None = None,
    statuses: Sequence[str] | None = None,
) -> list[Run]:
    """Keep runs matching the chosen jobs and statuses. An empty choice means all."""
    return [
        r
        for r in runs
        if (not jobs or r.job_name in jobs) and (not statuses or r.status in statuses)
    ]


def open_failures(runs: Iterable[Run]) -> list[Run]:
    """Failed runs nobody has acknowledged yet, newest first."""
    failures = [r for r in runs if r.status == FAILED and not r.is_acknowledged]
    return sorted(failures, key=lambda r: r.started_at, reverse=True)


def has_active_rerun(run: Run, runs: Iterable[Run]) -> bool:
    return any(r.rerun_of == run.run_id and r.status in ACTIVE_STATUSES for r in runs)


def rerun_blocker(run: Run, runs: Iterable[Run]) -> str | None:
    """Why this run cannot be rerun, or None if it can."""
    if run.status != FAILED:
        return "Only failed runs can be rerun."
    if has_active_rerun(run, runs):
        return "A rerun of this run is already queued or running."
    return None


def acknowledge_blocker(run: Run, note: str | None) -> str | None:
    """Why this run cannot be acknowledged with this note, or None if it can."""
    if run.status != FAILED:
        return "Only failed runs can be acknowledged."
    if run.is_acknowledged:
        return "This failure has already been acknowledged."
    text = (note or "").strip()
    if not text:
        return "Add a note saying what happened before acknowledging."
    if len(text) > MAX_NOTE_LENGTH:
        return f"Keep the note to {MAX_NOTE_LENGTH} characters or fewer."
    return None


def failures_by_day(runs: Iterable[Run], start: date, end: date) -> list[tuple[date, int]]:
    """Failed runs per day from start to end inclusive, with zero for quiet days."""
    counts = Counter(r.started_at.date() for r in runs if r.status == FAILED)
    days = (end - start).days + 1
    return [
        (start + timedelta(days=i), counts.get(start + timedelta(days=i), 0)) for i in range(days)
    ]


def job_summary(runs: Iterable[Run]) -> list[dict]:
    """One row per job: run count, success rate, latest status and open failures."""
    by_job: dict[str, list[Run]] = {}
    for r in runs:
        by_job.setdefault(r.job_name, []).append(r)
    summary = []
    for job in sorted(by_job):
        job_runs = by_job[job]
        latest = max(job_runs, key=lambda r: r.started_at)
        summary.append(
            {
                "job": job,
                "runs": len(job_runs),
                "success_rate": success_rate(job_runs),
                "avg_duration_min": average_duration(job_runs),
                "last_status": latest.status,
                "last_started_at": latest.started_at,
                "open_failures": len(open_failures(job_runs)),
            }
        )
    return summary
