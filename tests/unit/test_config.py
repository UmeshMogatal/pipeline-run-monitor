"""Unit tests for config: backend choice, the app clock, the local user and credentials.

Each test changes environment variables or Streamlit's secrets with monkeypatch, which
puts them back afterwards. The autouse fixture in tests/conftest.py has already set
APP_BACKEND=memory, APP_NOW and APP_USER, so a test removes one with delenv when it needs
the unset behaviour.

Run with: uv run pytest tests/unit/test_config.py
"""

import sys
import types
from datetime import datetime

import pytest
import streamlit as st

from pipeline_monitor import config
from tests.conftest import NOW


def fake_snowpark_context(monkeypatch, get_active_session):
    """Stand in for snowflake.snowpark.context, so tests need no Snowflake package."""
    context = types.ModuleType("snowflake.snowpark.context")
    context.get_active_session = get_active_session
    snowpark = types.ModuleType("snowflake.snowpark")
    snowpark.context = context
    snowflake = types.ModuleType("snowflake")
    snowflake.snowpark = snowpark
    monkeypatch.setitem(sys.modules, "snowflake", snowflake)
    monkeypatch.setitem(sys.modules, "snowflake.snowpark", snowpark)
    monkeypatch.setitem(sys.modules, "snowflake.snowpark.context", context)


# Test classes only group related tests. pytest finds any class named Test* without
# needing it to inherit from anything.
class TestActiveSession:
    def test_returns_the_session_streamlit_in_snowflake_provides(self, monkeypatch):
        session = object()
        fake_snowpark_context(monkeypatch, lambda: session)

        assert config.active_session() is session

    def test_returns_none_when_there_is_no_session(self, monkeypatch):
        # Outside Snowflake get_active_session raises. The app must treat that as "no session".
        def no_session():
            raise RuntimeError("No active session")

        fake_snowpark_context(monkeypatch, no_session)

        assert config.active_session() is None


class TestBackend:
    # parametrize runs the test once per value, each reported as its own test.
    @pytest.mark.parametrize("value", ["memory", "snowflake", "  Memory ", "SNOWFLAKE"])
    def test_explicit_choice_ignores_case_and_spaces(self, monkeypatch, value):
        monkeypatch.setenv("APP_BACKEND", value)

        assert config.backend() == value.strip().lower()

    def test_unknown_value_is_rejected(self, monkeypatch):
        # A typo must fail loudly, not quietly fall back to a backend nobody chose.
        monkeypatch.setenv("APP_BACKEND", "postgres")

        with pytest.raises(ValueError, match="'memory' or 'snowflake', not 'postgres'"):
            config.backend()

    def test_defaults_to_snowflake_when_a_session_exists(self, monkeypatch):
        # With APP_BACKEND unset, the deployed app picks Snowflake on its own.
        monkeypatch.delenv("APP_BACKEND")
        monkeypatch.setattr(config, "active_session", lambda: object())

        assert config.backend() == config.SNOWFLAKE

    def test_defaults_to_memory_without_a_session(self, monkeypatch):
        monkeypatch.delenv("APP_BACKEND")
        monkeypatch.setattr(config, "active_session", lambda: None)

        assert config.backend() == config.MEMORY


class TestNow:
    def test_pinned_time_wins(self):
        # APP_NOW is set by the autouse fixture, so it is what config.now returns.
        assert config.now() == NOW

    def test_pinned_time_wins_on_snowflake_too(self, monkeypatch):
        monkeypatch.setenv("APP_BACKEND", "snowflake")

        assert config.now() == NOW

    def test_memory_backend_uses_the_seed_clock(self, monkeypatch):
        # Without APP_NOW, the memory backend still shows the seed as if it were fresh.
        monkeypatch.delenv("APP_NOW")

        assert config.now() == config.SEED_NOW

    def test_snowflake_backend_uses_real_utc_time_without_a_timezone(self, monkeypatch):
        monkeypatch.delenv("APP_NOW")
        monkeypatch.setenv("APP_BACKEND", "snowflake")
        # Arrange: note the time just before, since the real clock cannot be pinned here.
        before = datetime.now(config.UTC).replace(tzinfo=None)

        # Act
        result = config.now()

        # Assert: naive (no timezone), like the stored timestamps, and between the two reads.
        assert result.tzinfo is None
        assert before <= result <= datetime.now(config.UTC).replace(tzinfo=None)


class TestLocalUserOverride:
    def test_returns_the_configured_name(self):
        # test.user comes from the autouse fixture.
        assert config.local_user_override() == "test.user"

    @pytest.mark.parametrize("value", ["", "   "])
    def test_blank_means_no_override(self, monkeypatch, value):
        # A blank APP_USER must not record actions under an empty name.
        monkeypatch.setenv("APP_USER", value)

        assert config.local_user_override() is None

    def test_unset_means_no_override(self, monkeypatch):
        monkeypatch.delenv("APP_USER")

        assert config.local_user_override() is None


class TestLocalConnectionParams:
    # st.secrets is replaced with a plain dict, so no secrets.toml file is needed or read.
    GOOD = {"account": "acme", "user": "dev", "token": "secret", "warehouse": "WH"}

    def test_returns_the_snowflake_connection_settings(self, monkeypatch):
        monkeypatch.setattr(st, "secrets", {"connections": {"snowflake": self.GOOD}})

        assert config.local_connection_params() == self.GOOD

    def test_missing_section_explains_how_to_create_the_file(self, monkeypatch):
        monkeypatch.setattr(st, "secrets", {})

        with pytest.raises(RuntimeError, match="secrets.toml.example"):
            config.local_connection_params()

    def test_missing_file_explains_how_to_create_it(self, monkeypatch):
        # st.secrets raises FileNotFoundError when there is no secrets.toml at all.
        class NoSecretsFile:
            def __getitem__(self, key):
                raise FileNotFoundError("no secrets.toml")

        monkeypatch.setattr(st, "secrets", NoSecretsFile())

        with pytest.raises(RuntimeError, match="secrets.toml.example"):
            config.local_connection_params()

    def test_names_every_missing_value(self, monkeypatch):
        # Empty and None both count as missing, and the error lists them all at once.
        params = {**self.GOOD, "user": "", "token": None}
        monkeypatch.setattr(st, "secrets", {"connections": {"snowflake": params}})

        with pytest.raises(RuntimeError, match="missing values for: user, token"):
            config.local_connection_params()
