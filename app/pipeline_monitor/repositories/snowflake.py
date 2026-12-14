"""Snowflake backend. Reads and writes the PIPELINE_RUNS table in the app's own schema.

Every value is passed as a bound parameter; nothing is formatted into the SQL text.

Unit tests and AppTest never reach this file: they use the memory backend. It is checked by
the opt-in smoke tests in tests/integration/, which run against the sandbox only.
"""

from datetime import datetime

from pipeline_monitor.domain.models import Run

_COLUMNS = (
    "run_id, job_name, started_at, finished_at, status, rows_loaded, error_message, "
    "triggered_by, rerun_of, acknowledged_by, acknowledged_at, ack_note"
)


class SnowflakeRunRepository:
    """Implements RunRepository on the PIPELINE_RUNS table, through a Snowpark session."""

    def __init__(self, session):
        self._session = session

    def list_runs(self) -> list[Run]:
        rows = self._session.sql(
            "select run_id, job_name, started_at, finished_at, status, rows_loaded, "
            "error_message, triggered_by, rerun_of, acknowledged_by, acknowledged_at, ack_note "
            "from PIPELINE_RUNS order by started_at desc"
        ).collect()
        # Snowflake returns unquoted column names in upper case.
        return [
            Run(
                run_id=r["RUN_ID"],
                job_name=r["JOB_NAME"],
                started_at=r["STARTED_AT"],
                status=r["STATUS"],
                finished_at=r["FINISHED_AT"],
                rows_loaded=r["ROWS_LOADED"],
                error_message=r["ERROR_MESSAGE"],
                triggered_by=r["TRIGGERED_BY"],
                rerun_of=r["RERUN_OF"],
                acknowledged_by=r["ACKNOWLEDGED_BY"],
                acknowledged_at=r["ACKNOWLEDGED_AT"],
                ack_note=r["ACK_NOTE"],
            )
            for r in rows
        ]

    def add_run(self, run: Run) -> None:
        self._session.sql(
            "insert into PIPELINE_RUNS (" + _COLUMNS + ") "
            "values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            params=[
                run.run_id,
                run.job_name,
                run.started_at,
                run.finished_at,
                run.status,
                run.rows_loaded,
                run.error_message,
                run.triggered_by,
                run.rerun_of,
                run.acknowledged_by,
                run.acknowledged_at,
                run.ack_note,
            ],
        ).collect()

    def acknowledge(self, run_id: str, user: str, note: str, at: datetime) -> None:
        self._session.sql(
            "update PIPELINE_RUNS set acknowledged_by = ?, acknowledged_at = ?, ack_note = ? "
            # "acknowledged_by is null" stops a second user overwriting the first acknowledgement.
            "where run_id = ? and acknowledged_by is null",
            params=[user, at, note, run_id],
        ).collect()
