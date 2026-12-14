"""Unit tests for bootstrap.build_service: the right backend for each setting.

The Snowflake paths are tested without Snowflake: the repository and the Snowpark session
builder are replaced with small fakes, so these tests only check the wiring, in
milliseconds and with no network. Real Snowflake is covered by tests/integration.

Run with: uv run pytest tests/unit/test_bootstrap.py
"""

import sys
import types

import pytest

from pipeline_monitor import bootstrap, config
from pipeline_monitor.repositories import snowflake as snowflake_module
from pipeline_monitor.repositories.memory import MemoryRunRepository
from tests.conftest import NOW


class FakeRepository:
    """Records the session it was given, instead of connecting to Snowflake."""

    def __init__(self, session):
        self.session = session


@pytest.fixture
def snowflake_backend(monkeypatch):
    """Choose the Snowflake backend, with FakeRepository in place of the real one."""
    monkeypatch.setenv("APP_BACKEND", "snowflake")
    monkeypatch.setattr(snowflake_module, "SnowflakeRunRepository", FakeRepository)


def fake_session_builder(monkeypatch, session, seen_params):
    """Stand in for snowflake.snowpark.Session.builder.configs(...).getOrCreate()."""

    class Builder:
        def configs(self, params):
            seen_params.append(params)
            return self

        def getOrCreate(self):  # noqa: N802 (Snowpark's own method name)
            return session

    # Put fake modules in sys.modules, so `from snowflake.snowpark import Session` inside
    # bootstrap finds them even where the Snowflake package is not installed.
    snowpark = types.ModuleType("snowflake.snowpark")
    snowpark.Session = types.SimpleNamespace(builder=Builder())
    snowflake = types.ModuleType("snowflake")
    snowflake.snowpark = snowpark
    monkeypatch.setitem(sys.modules, "snowflake", snowflake)
    monkeypatch.setitem(sys.modules, "snowflake.snowpark", snowpark)


def test_memory_backend_loads_the_seed():
    # The default test setting (APP_BACKEND=memory) gives a service on the full seed.
    service = bootstrap.build_service()

    assert isinstance(service._repo, MemoryRunRepository)
    assert len(service.runs()) == 276


def test_service_uses_the_app_clock():
    # The service reads the time from config.now, so APP_NOW pins it.
    assert bootstrap.build_service().now() == NOW


def test_snowflake_backend_uses_the_session_streamlit_in_snowflake_provides(
    monkeypatch, snowflake_backend
):
    # Inside Snowflake, the existing session is used and no new connection is opened.
    # Arrange: pretend Streamlit in Snowflake provides a session.
    session = object()
    monkeypatch.setattr(config, "active_session", lambda: session)

    # Act
    service = bootstrap.build_service()

    # Assert: the repository got that exact session.
    assert isinstance(service._repo, FakeRepository)
    assert service._repo.session is session


def test_snowflake_backend_connects_with_local_credentials_outside_snowflake(
    monkeypatch, snowflake_backend
):
    # Running locally against Snowflake, a session is built from the secrets.toml settings.
    # Arrange: no active session, fake credentials and a fake session builder.
    session = object()
    params = {"account": "acme", "user": "dev", "token": "secret"}
    seen_params = []
    monkeypatch.setattr(config, "active_session", lambda: None)
    monkeypatch.setattr(config, "local_connection_params", lambda: params)
    fake_session_builder(monkeypatch, session, seen_params)

    # Act
    service = bootstrap.build_service()

    # Assert: the builder got the credentials, and the repository got the new session.
    assert seen_params == [params]
    assert service._repo.session is session
