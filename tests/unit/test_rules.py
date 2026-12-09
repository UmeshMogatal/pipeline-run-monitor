from datetime import date, datetime

import pytest

from pipeline_monitor.domain import rules
from pipeline_monitor.domain.models import FAILED, QUEUED, RUNNING, SUCCEEDED
from tests.conftest import make_run


class TestDuration:
    def test_finished_run(self):
        run = make_run(
            started_at=datetime(2026, 1, 1, 2, 0), finished_at=datetime(2026, 1, 1, 2, 7, 30)
        )
        assert rules.duration_minutes(run) == 7.5

    def test_unfinished_run_has_no_duration(self):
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
    runs = [
        make_run("a", SUCCEEDED, job_name="ingest_orders"),
        make_run("b", FAILED, job_name="ingest_orders"),
        make_run("c", FAILED, job_name="sync_payments"),
    ]

    def test_empty_filters_keep_everything(self):
        assert len(rules.filter_runs(self.runs, [], [])) == 3

    def test_job_and_status_combine(self):
        result = rules.filter_runs(self.runs, ["ingest_orders"], [FAILED])
        assert [r.run_id for r in result] == ["b"]


class TestOpenFailures:
    def test_excludes_acknowledged_and_successful_runs(self):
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
        run = make_run("run-1", status)
        assert rules.rerun_blocker(run, [run]) == "Only failed runs can be rerun."

    @pytest.mark.parametrize("rerun_status", [QUEUED, RUNNING])
    def test_blocked_while_a_rerun_is_active(self, rerun_status):
        run = make_run("run-1")
        rerun = make_run("run-2", rerun_status, rerun_of="run-1", finished_at=None)
        assert "already queued or running" in rules.rerun_blocker(run, [run, rerun])

    def test_allowed_again_after_the_rerun_finished(self):
        run = make_run("run-1")
        rerun = make_run("run-2", FAILED, rerun_of="run-1")
        assert rules.rerun_blocker(run, [run, rerun]) is None


class TestAcknowledgeBlocker:
    def test_valid_note(self):
        assert rules.acknowledge_blocker(make_run(), "Vendor outage") is None

    @pytest.mark.parametrize("note", [None, "", "   "])
    def test_note_is_required(self, note):
        assert "Add a note" in rules.acknowledge_blocker(make_run(), note)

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
        assert rules.window_bounds(date(2026, 1, 15), 7) == (
            date(2026, 1, 9),
            date(2026, 1, 15),
            date(2026, 1, 2),
            date(2026, 1, 8),
        )

    def test_runs_between_includes_both_end_days(self):
        runs = [
            make_run("before", started_at=datetime(2026, 1, 8, 23, 59)),
            make_run("first", started_at=datetime(2026, 1, 9, 0, 0)),
            make_run("last", started_at=datetime(2026, 1, 15, 23, 59)),
        ]
        result = rules.runs_between(runs, date(2026, 1, 9), date(2026, 1, 15))
        assert [r.run_id for r in result] == ["first", "last"]


class TestFailuresByDay:
    def test_includes_days_with_no_failures(self):
        runs = [
            make_run(started_at=datetime(2026, 1, 13, 2)),
            make_run(started_at=datetime(2026, 1, 13, 14)),
            make_run(status=SUCCEEDED, started_at=datetime(2026, 1, 14, 2)),
        ]
        result = rules.failures_by_day(runs, date(2026, 1, 12), date(2026, 1, 14))
        assert result == [(date(2026, 1, 12), 0), (date(2026, 1, 13), 2), (date(2026, 1, 14), 0)]


class TestJobSummary:
    def test_one_row_per_job_with_latest_status(self):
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
