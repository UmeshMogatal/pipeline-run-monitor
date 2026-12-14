"""Unit tests for domain/rules.py: the business logic, with no Streamlit and no storage.

This is the fastest layer and the one to reach for first. Each test builds a few runs with
make_run (from tests/conftest.py), stating only the fields that matter, calls one rule and
checks the answer. A rule bug shows up here with a precise message, rather than as a wrong
number somewhere on a page.

Run with: uv run pytest tests/unit
"""

from datetime import date, datetime, timedelta

import pytest

from pipeline_monitor.domain import rules
from pipeline_monitor.domain.models import FAILED, QUEUED, RUNNING, SUCCEEDED
from tests.conftest import make_run


class TestDuration:
    def test_finished_run(self):
        # Seconds count: 7 min 30 s is 7.5, not 7.
        run = make_run(
            started_at=datetime(2026, 1, 1, 2, 0), finished_at=datetime(2026, 1, 1, 2, 7, 30)
        )
        assert rules.duration_minutes(run) == 7.5

    def test_unfinished_run_has_no_duration(self):
        # None, not 0, so a running job does not drag the average down.
        assert rules.duration_minutes(make_run(status=RUNNING, finished_at=None)) is None

    def test_average_ignores_unfinished_runs(self):
        runs = [
            make_run(finished_at=datetime(2026, 1, 14, 2, 10)),  # 10 min
            make_run(finished_at=datetime(2026, 1, 14, 2, 20)),  # 20 min
            make_run(status=RUNNING, finished_at=None),
        ]
        assert rules.average_duration(runs) == 15.0


class TestSuccessRate:
    def test_counts_only_finished_runs(self):
        # Queued and running runs have no outcome yet, so they are left out: 2 of 3, not 2 of 5.
        runs = [
            make_run(status=SUCCEEDED),
            make_run(status=SUCCEEDED),
            make_run(status=FAILED),
            make_run(status=RUNNING, finished_at=None),
            make_run(status=QUEUED, finished_at=None),
        ]
        assert rules.success_rate(runs) == pytest.approx(2 / 3)

    def test_no_finished_runs_gives_none(self):
        assert rules.success_rate([make_run(status=RUNNING, finished_at=None)]) is None

    def test_empty_list_gives_none(self):
        assert rules.success_rate([]) is None


class TestFilterRuns:
    # Shared by the tests in this class. Frozen runs mean no test can change them.
    runs = [
        make_run("a", SUCCEEDED, job_name="ingest_orders"),
        make_run("b", FAILED, job_name="ingest_orders"),
        make_run("c", FAILED, job_name="sync_payments"),
    ]

    def test_empty_filters_keep_everything(self):
        # Empty multiselects mean "all", not "none".
        assert len(rules.filter_runs(self.runs, [], [])) == 3

    def test_job_and_status_combine(self):
        result = rules.filter_runs(self.runs, ["ingest_orders"], [FAILED])
        assert [r.run_id for r in result] == ["b"]


class TestOpenFailures:
    def test_excludes_acknowledged_and_successful_runs(self):
        # Only unacknowledged failures count, and the newest comes first.
        runs = [
            make_run("old", started_at=datetime(2026, 1, 10)),
            make_run("new", started_at=datetime(2026, 1, 14)),
            make_run("done", acknowledged_by="someone"),
            make_run("ok", SUCCEEDED),
        ]
        assert [r.run_id for r in rules.open_failures(runs)] == ["new", "old"]


class TestRerunBlocker:
    def test_failed_run_can_be_rerun(self):
        run = make_run("run-1")
        assert rules.rerun_blocker(run, [run]) is None

    @pytest.mark.parametrize("status", [SUCCEEDED, RUNNING, QUEUED])
    def test_only_failed_runs(self, status):
        # Runs once for each status in the parametrize list above.
        run = make_run("run-1", status)
        assert rules.rerun_blocker(run, [run]) == "Only failed runs can be rerun."

    @pytest.mark.parametrize("rerun_status", [QUEUED, RUNNING])
    def test_blocked_while_a_rerun_is_active(self, rerun_status):
        # Catches double clicks queueing the same rerun twice.
        run = make_run("run-1")
        rerun = make_run("run-2", rerun_status, rerun_of="run-1", finished_at=None)
        assert "already queued or running" in rules.rerun_blocker(run, [run, rerun])

    def test_allowed_again_after_the_rerun_finished(self):
        # Once the rerun has finished (even if it failed too), another rerun is allowed.
        run = make_run("run-1")
        rerun = make_run("run-2", FAILED, rerun_of="run-1")
        assert rules.rerun_blocker(run, [run, rerun]) is None


class TestAcknowledgeBlocker:
    def test_valid_note(self):
        assert rules.acknowledge_blocker(make_run(), "Vendor outage") is None

    @pytest.mark.parametrize("note", [None, "", "   "])
    def test_note_is_required(self, note):
        assert "Add a note" in rules.acknowledge_blocker(make_run(), note)

    # The two limit tests check both sides of the boundary, where off-by-one bugs live.
    def test_note_at_the_limit_is_allowed(self):
        assert rules.acknowledge_blocker(make_run(), "x" * rules.MAX_NOTE_LENGTH) is None

    def test_note_over_the_limit_is_rejected(self):
        note = "x" * (rules.MAX_NOTE_LENGTH + 1)
        assert "500 characters" in rules.acknowledge_blocker(make_run(), note)

    def test_cannot_acknowledge_twice(self):
        run = make_run(acknowledged_by="someone")
        assert "already been acknowledged" in rules.acknowledge_blocker(run, "note")

    def test_cannot_acknowledge_a_success(self):
        assert "Only failed runs" in rules.acknowledge_blocker(make_run(status=SUCCEEDED), "note")


class TestWindows:
    def test_window_and_the_one_before_it(self):
        # 7 days ending today (9th to 15th), then the 7 days before (2nd to 8th), no gap.
        assert rules.window_bounds(date(2026, 1, 15), 7) == (
            date(2026, 1, 9),
            date(2026, 1, 15),
            date(2026, 1, 2),
            date(2026, 1, 8),
        )

    def test_runs_between_includes_both_end_days(self):
        # Runs at the very start and end of the range count; one minute before does not.
        runs = [
            make_run("before", started_at=datetime(2026, 1, 8, 23, 59)),
            make_run("first", started_at=datetime(2026, 1, 9, 0, 0)),
            make_run("last", started_at=datetime(2026, 1, 15, 23, 59)),
        ]
        result = rules.runs_between(runs, date(2026, 1, 9), date(2026, 1, 15))
        assert [r.run_id for r in result] == ["first", "last"]


class TestShiftTimes:
    def test_moves_every_timestamp_and_keeps_missing_ones_missing(self):
        # Arrange: one finished, acknowledged run and one still running (no finish time).
        offset = timedelta(hours=5, minutes=30)
        done = make_run(acknowledged_by="a", acknowledged_at=datetime(2026, 1, 14, 20, 0))
        running = make_run(status=RUNNING, finished_at=None)

        # Act
        moved_done, moved_running = rules.shift_times([done, running], offset)

        # Assert: every timestamp moves, None stays None, and nothing else changes.
        assert moved_done.started_at == datetime(2026, 1, 14, 7, 30)
        assert moved_done.finished_at == datetime(2026, 1, 14, 7, 40)
        assert moved_done.acknowledged_at == datetime(2026, 1, 15, 1, 30)  # next day in IST
        assert moved_running.finished_at is None
        assert moved_done.run_id == done.run_id and moved_done.status == done.status


class TestDailyTrend:
    # A quiet day (12th), a busy day (13th) and a day with only a running job (14th).
    runs = [
        make_run(started_at=datetime(2026, 1, 13, 2), finished_at=datetime(2026, 1, 13, 2, 10)),
        make_run(
            status=SUCCEEDED,
            started_at=datetime(2026, 1, 13, 14),
            finished_at=datetime(2026, 1, 13, 14, 20),
        ),
        make_run(status=RUNNING, started_at=datetime(2026, 1, 14, 2), finished_at=None),
        make_run(started_at=datetime(2026, 1, 20, 2)),  # after the range
    ]

    def test_one_row_per_day_so_every_trend_covers_the_same_days(self):
        result = rules.daily_trend(self.runs, date(2026, 1, 12), date(2026, 1, 14))
        assert [row["day"] for row in result] == [
            date(2026, 1, 12),
            date(2026, 1, 13),
            date(2026, 1, 14),
        ]

    def test_each_day_has_its_own_failures_rate_and_duration(self):
        quiet, busy, running = rules.daily_trend(self.runs, date(2026, 1, 12), date(2026, 1, 14))
        assert busy["failed"] == 1
        assert busy["success_rate"] == 0.5
        assert busy["avg_duration_min"] == 15.0  # 10 and 20 min

        # Nothing finished: no rate and no duration, rather than a misleading zero.
        for day in (quiet, running):
            assert day["failed"] == 0
            assert day["success_rate"] is None
            assert day["avg_duration_min"] is None


class TestDailyOutcomes:
    def test_every_day_has_a_count_for_every_status(self):
        # Zero counts are included, so every bar in the stacked chart has all four statuses.
        runs = [
            make_run(started_at=datetime(2026, 1, 13, 2)),
            make_run(started_at=datetime(2026, 1, 13, 14)),
            make_run(status=SUCCEEDED, started_at=datetime(2026, 1, 14, 2)),
        ]
        result = rules.daily_outcomes(runs, date(2026, 1, 13), date(2026, 1, 14))
        counts = {(day, status): n for day, status, n in result}

        assert len(result) == 2 * 4
        assert counts[(date(2026, 1, 13), FAILED)] == 2
        assert counts[(date(2026, 1, 14), SUCCEEDED)] == 1
        assert counts[(date(2026, 1, 14), FAILED)] == 0


class TestDaysOpen:
    # Calendar days, not 24-hour periods: the label on the page says "today" or "1 day ago".
    @pytest.mark.parametrize(
        "started, expected",
        [
            (datetime(2026, 1, 15, 0, 5), 0),  # earlier today
            (datetime(2026, 1, 14, 23, 59), 1),  # yesterday, even if only minutes ago
            (datetime(2026, 1, 5, 9, 0), 10),
        ],
        # Readable names in the test report, such as test_counts_calendar_days[yesterday-23:59].
        ids=["earlier-today", "yesterday-23:59", "ten-days-ago"],
    )
    def test_counts_calendar_days(self, started, expected):
        run = make_run(started_at=started)
        assert rules.days_open(run, datetime(2026, 1, 15, 9, 0)) == expected


def test_failed_count_ignores_other_statuses():
    # Only failed runs count towards the Failed runs card.
    runs = [make_run(), make_run(status=SUCCEEDED), make_run(status=RUNNING, finished_at=None)]
    assert rules.failed_count(runs) == 1


class TestJobSummary:
    def test_one_row_per_job_with_latest_status(self):
        # Jobs sorted by name, with the status of each job's most recent run.
        runs = [
            make_run("a", FAILED, job_name="ingest_orders", started_at=datetime(2026, 1, 13)),
            make_run("b", SUCCEEDED, job_name="ingest_orders", started_at=datetime(2026, 1, 14)),
            make_run("c", SUCCEEDED, job_name="sync_payments"),
        ]
        summary = {row["job"]: row for row in rules.job_summary(runs)}
        assert list(summary) == ["ingest_orders", "sync_payments"]
        assert summary["ingest_orders"]["runs"] == 2
        assert summary["ingest_orders"]["success_rate"] == 0.5
        assert summary["ingest_orders"]["last_status"] == SUCCEEDED
        assert summary["ingest_orders"]["open_failures"] == 1
        assert summary["ingest_orders"]["failed"] == 1

    def test_durations_are_oldest_first_and_skip_unfinished_runs(self):
        # The runs are given out of order. The trend line must read left to right in time.
        runs = [
            make_run(
                "late",
                SUCCEEDED,
                started_at=datetime(2026, 1, 14, 2),
                finished_at=datetime(2026, 1, 14, 2, 30),
            ),
            make_run(
                "early",
                SUCCEEDED,
                started_at=datetime(2026, 1, 13, 2),
                finished_at=datetime(2026, 1, 13, 2, 10),
            ),
            make_run("now", RUNNING, started_at=datetime(2026, 1, 15, 2), finished_at=None),
        ]
        (row,) = rules.job_summary(runs)
        assert row["durations"] == [10.0, 30.0]
        assert row["last_status"] == RUNNING
