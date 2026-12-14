"""Smoke tests for the objects and permissions the deployed app depends on.

Opt-in: see conftest.py. The read-only checks look at the real sandbox objects. The round
trip runs on a scratch copy of the table that is dropped afterwards.

They catch what the memory backend cannot: a missing grant, a column type that does not
match the Run model, or SQL in the Snowflake repository that only fails on Snowflake.
Each assertion message says which deploy script to run when it fails.

Run with: RUN_SNOWFLAKE_TESTS=1 uv run --extra snowflake pytest tests/integration
"""

from dataclasses import fields, replace
from datetime import datetime

import pytest

from pipeline_monitor.domain.models import FAILED, SCHEDULED, Run
from tests.integration.conftest import SANDBOX

# Marks every test in this file, so `pytest -m "not snowflake"` can skip them.
pytestmark = pytest.mark.snowflake

# The column types the app relies on. NTZ ("no time zone") matches the naive UTC datetimes
# in the Run model.
EXPECTED_TYPES = {
    "RUN_ID": "TEXT",
    "JOB_NAME": "TEXT",
    "STARTED_AT": "TIMESTAMP_NTZ",
    "FINISHED_AT": "TIMESTAMP_NTZ",
    "STATUS": "TEXT",
    "ROWS_LOADED": "NUMBER",
    "ERROR_MESSAGE": "TEXT",
    "TRIGGERED_BY": "TEXT",
    "RERUN_OF": "TEXT",
    "ACKNOWLEDGED_BY": "TEXT",
    "ACKNOWLEDGED_AT": "TIMESTAMP_NTZ",
    "ACK_NOTE": "TEXT",
}


def test_schema_exists_in_the_sandbox_database(session):
    # The first thing 01_setup.sql creates. Without it every other check fails less clearly.
    found = session.sql(
        "select count(*) as n from information_schema.schemata where schema_name = ?",
        params=[SANDBOX["schema"]],
    ).collect()[0]["N"]

    assert found == 1, f"Schema {SANDBOX['schema']} is missing: run deploy/sql/01_setup.sql"


def test_table_columns_match_the_run_model_and_expected_types(session):
    # Catches drift between the table and the Run dataclass, in either direction.
    rows = session.sql(
        "select column_name, data_type from information_schema.columns "
        "where table_schema = current_schema() and table_name = 'PIPELINE_RUNS'"
    ).collect()
    actual = {r["COLUMN_NAME"]: r["DATA_TYPE"] for r in rows}

    assert actual == EXPECTED_TYPES
    assert set(actual) == {f.name.upper() for f in fields(Run)}


def test_stage_for_the_app_files_exists(session):
    # The stage created by 01_setup.sql for the app's files.
    assert len(session.sql("show stages like 'APP_STAGE'").collect()) == 1


def test_role_can_use_the_warehouse_and_read_the_table(session):
    # A count needs a running warehouse and SELECT, and shows the seed has been loaded.
    count = session.sql("select count(*) as n from PIPELINE_RUNS").collect()[0]["N"]

    assert count > 0, "PIPELINE_RUNS is empty: run deploy/sql/02_seed.sql"


def test_role_has_the_privileges_the_app_needs_on_the_table(session):
    # The app reads runs, inserts reruns and updates acknowledgements.
    grants = session.sql("show grants on table PIPELINE_RUNS").collect()
    privileges = {r["privilege"] for r in grants if r["grantee_name"] == SANDBOX["role"]}

    assert "OWNERSHIP" in privileges or {"SELECT", "INSERT", "UPDATE"} <= privileges


def test_streamlit_app_is_deployed(session):
    # Fails until 03_deploy.sql has been run.
    apps = session.sql("show streamlits like 'PIPELINE_RUN_MONITOR'").collect()

    assert len(apps) == 1, "Not deployed yet: run deploy/sql/03_deploy.sql"


def test_run_survives_a_round_trip_through_the_repository(scratch_repository):
    # Every field written by add_run comes back unchanged from list_runs, types included.
    # Arrange
    run = Run(
        run_id="smoke-1",
        job_name="ingest_orders",
        started_at=datetime(2026, 1, 14, 2, 0),
        finished_at=datetime(2026, 1, 14, 2, 10),
        status=FAILED,
        rows_loaded=0,
        error_message="Boom",
        triggered_by=SCHEDULED,
    )

    # Act
    scratch_repository.add_run(run)

    # Assert: equal dataclasses mean every field matched.
    assert scratch_repository.list_runs() == [run]


def test_acknowledge_is_recorded_and_cannot_be_overwritten(scratch_repository):
    # Arrange: one unacknowledged failure in the scratch table.
    run = Run(
        run_id="smoke-2",
        job_name="ingest_orders",
        started_at=datetime(2026, 1, 14, 2, 0),
        status=FAILED,
    )
    first_at = datetime(2026, 1, 14, 9, 0)
    scratch_repository.add_run(run)

    # Act: two users acknowledge it, one after the other.
    scratch_repository.acknowledge("smoke-2", "first.user", "Vendor outage", first_at)
    scratch_repository.acknowledge("smoke-2", "second.user", "Too late", datetime(2026, 1, 15))

    # Assert: the first acknowledgement is kept. The SQL's "acknowledged_by is null" guard
    # stops the second one overwriting it.
    assert scratch_repository.list_runs() == [
        replace(
            run, acknowledged_by="first.user", acknowledged_at=first_at, ack_note="Vendor outage"
        )
    ]
