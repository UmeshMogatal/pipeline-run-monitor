"""Pure business rules: no Streamlit, no Snowflake, so they unit-test in milliseconds.

The pages only draw what these functions return. Keeping the logic here, rather than in
views/, means each rule can be tested with a few hand-made runs (tests/unit/test_rules.py)
instead of starting the app, and the same rule serves every page that needs it.
"""

import os
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import replace
from datetime import date, datetime, timedelta

from pipeline_monitor.domain.models import (
    ACTIVE_STATUSES,
    FAILED,
    FINISHED_STATUSES,
    STATUSES,
    SUCCEEDED,
    Run,
)

# Shared by the rule below and the text area's max_chars on the Runs page.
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
    """Mean duration in minutes of the finished runs, or None if none have finished."""
    durations = [d for d in (duration_minutes(r) for r in runs) if d is not None]
    if not durations:
        return None
    return round(sum(durations) / len(durations), 1)


def runs_since(runs: Iterable[Run], since: datetime) -> list[Run]:
    """Runs that started at or after since."""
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
    """True if a rerun of this run is still queued or running."""
    return any(r.rerun_of == run.run_id and r.status in ACTIVE_STATUSES for r in runs)


def rerun_blocker(run: Run, runs: Iterable[Run]) -> str | None:
    """Why this run cannot be rerun, or None if it can.

    Returning the reason, not just True or False, lets the page show it as help text on a
    disabled button and lets the service raise it as the error message.
    """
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


def shift_times(runs: Iterable[Run], offset: timedelta) -> list[Run]:
    """The same runs with every timestamp moved by offset, such as from UTC to local time.

    Display only: day boundaries and labels then follow local time. Actions still go to the
    service by run id, and the service stamps them in UTC.
    """

    def move(value: datetime | None) -> datetime | None:
        return None if value is None else value + offset

    return [
        replace(
            r,
            started_at=r.started_at + offset,
            finished_at=move(r.finished_at),
            acknowledged_at=move(r.acknowledged_at),
        )
        for r in runs
    ]


def failed_count(runs: Iterable[Run]) -> int:
    """How many of the runs failed, acknowledged or not."""
    return sum(r.status == FAILED for r in runs)


def days_open(run: Run, now: datetime) -> int:
    """Whole calendar days since the run started, so a run from today is 0."""
    return (now.date() - run.started_at.date()).days


def _days(start: date, end: date) -> list[date]:
    """Every date from start to end inclusive."""
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def daily_outcomes(runs: Iterable[Run], start: date, end: date) -> list[tuple[date, str, int]]:
    """Runs per day and status from start to end inclusive, with zero where there were none."""
    counts = Counter((r.started_at.date(), r.status) for r in runs)
    return [
        (day, status, counts.get((day, status), 0))
        for day in _days(start, end)
        for status in STATUSES
    ]


def daily_trend(runs: Iterable[Run], start: date, end: date) -> list[dict]:
    """One row per day from start to end inclusive: failures, success rate and duration.

    Every day in the range gets a row, so trends for different measures cover the same days.
    Rate and duration are None on a day with no finished runs.
    """
    by_day: dict[date, list[Run]] = {day: [] for day in _days(start, end)}
    for r in runs:
        if r.started_at.date() in by_day:
            by_day[r.started_at.date()].append(r)
    return [
        {
            "day": day,
            "failed": failed_count(day_runs),
            "success_rate": success_rate(day_runs),
            "avg_duration_min": average_duration(day_runs),
        }
        for day, day_runs in by_day.items()
    ]


def job_summary(runs: Iterable[Run]) -> list[dict]:
    """One row per job: volume, reliability, speed, latest run and open failures."""
    by_job: dict[str, list[Run]] = {}
    for r in runs:
        by_job.setdefault(r.job_name, []).append(r)
    summary = []
    for job in sorted(by_job):
        job_runs = sorted(by_job[job], key=lambda r: r.started_at)
        latest = job_runs[-1]
        summary.append(
            {
                "job": job,
                "runs": len(job_runs),
                "failed": failed_count(job_runs),
                "success_rate": success_rate(job_runs),
                "avg_duration_min": average_duration(job_runs),
                # Oldest first, finished runs only, for a trend line.
                "durations": [d for d in map(duration_minutes, job_runs) if d is not None],
                "last_status": latest.status,
                "last_started_at": latest.started_at,
                "open_failures": len(open_failures(job_runs)),
            }
        )
    return summary
