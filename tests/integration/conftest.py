"""Fixtures for the opt-in Snowflake smoke tests.

These tests connect to the sandbox, so they are skipped unless you ask for them:

    RUN_SNOWFLAKE_TESTS=1 uv run --extra snowflake pytest tests/integration

Credentials come from app/.streamlit/secrets.toml, the same file the app uses locally.
"""

import os
import tomllib
import uuid

import pytest

from pipeline_monitor.repositories.snowflake import SnowflakeRunRepository
from tests.conftest import ROOT

SECRETS_FILE = ROOT / "app" / ".streamlit" / "secrets.toml"

# The only place these tests may run. The session is checked against this before any query.
SANDBOX = {
    "role": "FR_POC_STREAMLIT_TESTS",
    "database": "POC_STREAMLIT_TESTS_DB",
    "schema": "PIPELINE_MONITOR",
    "warehouse": "POC_STREAMLIT_TESTS_WH",
}


@pytest.fixture(scope="session")
def session():
    if os.environ.get("RUN_SNOWFLAKE_TESTS") != "1":
        pytest.skip("Snowflake smoke tests are opt-in: set RUN_SNOWFLAKE_TESTS=1")
    pytest.importorskip("snowflake.snowpark", reason="run with: uv run --extra snowflake pytest")
    if not SECRETS_FILE.exists():
        pytest.skip(f"No credentials: copy secrets.toml.example to {SECRETS_FILE}")

    from snowflake.snowpark import Session

    params = tomllib.loads(SECRETS_FILE.read_text(encoding="utf-8"))["connections"]["snowflake"]
    session = Session.builder.configs(params).create()
    try:
        row = session.sql(
            "select current_role(), current_database(), current_schema(), current_warehouse()"
        ).collect()[0]
        actual = dict(zip(SANDBOX, row, strict=True))
        if actual != SANDBOX:
            pytest.fail(f"Connected to {actual}, not the sandbox {SANDBOX}. Nothing was run.")
        yield session
    finally:
        session.close()


@pytest.fixture
def scratch_repository(session):
    """A repository on a throwaway copy of the table, so the sandbox's real data is untouched.

    The schema name is generated here and the other names are constants, so formatting them
    into SQL is safe. Values never are: the repository binds those with ? parameters.
    """
    database, schema = SANDBOX["database"], SANDBOX["schema"]
    scratch = f"SMOKE_TEST_{uuid.uuid4().hex[:8].upper()}"
    session.sql(f"create schema {database}.{scratch}").collect()
    try:
        session.sql(
            f"create table {database}.{scratch}.PIPELINE_RUNS "
            f"like {database}.{schema}.PIPELINE_RUNS"
        ).collect()
        session.sql(f"use schema {database}.{scratch}").collect()
        yield SnowflakeRunRepository(session)
    finally:
        session.sql(f"use schema {database}.{schema}").collect()
        session.sql(f"drop schema if exists {database}.{scratch} cascade").collect()
