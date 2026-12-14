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

    snowpark = types.ModuleType("snowflake.snowpark")
    snowpark.Session = types.SimpleNamespace(builder=Builder())
    snowflake = types.ModuleType("snowflake")
    snowflake.snowpark = snowpark
    monkeypatch.setitem(sys.modules, "snowflake", snowflake)
    monkeypatch.setitem(sys.modules, "snowflake.snowpark", snowpark)


def test_memory_backend_loads_the_seed():
    service = bootstrap.build_service()

    assert isinstance(service._repo, MemoryRunRepository)
    assert len(service.runs()) == 136


def test_service_uses_the_app_clock():
    assert bootstrap.build_service().now() == NOW


def test_snowflake_backend_uses_the_session_streamlit_in_snowflake_provides(
    monkeypatch, snowflake_backend
):
    session = object()
    monkeypatch.setattr(config, "active_session", lambda: session)

    service = bootstrap.build_service()

    assert isinstance(service._repo, FakeRepository)
    assert service._repo.session is session


def test_snowflake_backend_connects_with_local_credentials_outside_snowflake(
    monkeypatch, snowflake_backend
):
    session = object()
    params = {"account": "acme", "user": "dev", "token": "secret"}
    seen_params = []
    monkeypatch.setattr(config, "active_session", lambda: None)
    monkeypatch.setattr(config, "local_connection_params", lambda: params)
    fake_session_builder(monkeypatch, session, seen_params)

    service = bootstrap.build_service()

    assert seen_params == [params]
    assert service._repo.session is session
