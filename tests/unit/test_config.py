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


class TestActiveSession:
    def test_returns_the_session_streamlit_in_snowflake_provides(self, monkeypatch):
        session = object()
        fake_snowpark_context(monkeypatch, lambda: session)

        assert config.active_session() is session

    def test_returns_none_when_there_is_no_session(self, monkeypatch):
        def no_session():
            raise RuntimeError("No active session")

        fake_snowpark_context(monkeypatch, no_session)

        assert config.active_session() is None


class TestBackend:
    @pytest.mark.parametrize("value", ["memory", "snowflake", "  Memory ", "SNOWFLAKE"])
    def test_explicit_choice_ignores_case_and_spaces(self, monkeypatch, value):
        monkeypatch.setenv("APP_BACKEND", value)

        assert config.backend() == value.strip().lower()

    def test_unknown_value_is_rejected(self, monkeypatch):
        monkeypatch.setenv("APP_BACKEND", "postgres")

        with pytest.raises(ValueError, match="'memory' or 'snowflake', not 'postgres'"):
            config.backend()

    def test_defaults_to_snowflake_when_a_session_exists(self, monkeypatch):
        monkeypatch.delenv("APP_BACKEND")
        monkeypatch.setattr(config, "active_session", lambda: object())

        assert config.backend() == config.SNOWFLAKE

    def test_defaults_to_memory_without_a_session(self, monkeypatch):
        monkeypatch.delenv("APP_BACKEND")
        monkeypatch.setattr(config, "active_session", lambda: None)

        assert config.backend() == config.MEMORY


class TestNow:
    def test_pinned_time_wins(self):
        assert config.now() == NOW

    def test_pinned_time_wins_on_snowflake_too(self, monkeypatch):
        monkeypatch.setenv("APP_BACKEND", "snowflake")

        assert config.now() == NOW

    def test_memory_backend_uses_the_seed_clock(self, monkeypatch):
        monkeypatch.delenv("APP_NOW")

        assert config.now() == config.SEED_NOW

    def test_snowflake_backend_uses_real_utc_time_without_a_timezone(self, monkeypatch):
        monkeypatch.delenv("APP_NOW")
        monkeypatch.setenv("APP_BACKEND", "snowflake")
        before = datetime.now(config.UTC).replace(tzinfo=None)

        result = config.now()

        assert result.tzinfo is None
        assert before <= result <= datetime.now(config.UTC).replace(tzinfo=None)


class TestLocalUserOverride:
    def test_returns_the_configured_name(self):
        assert config.local_user_override() == "test.user"

    @pytest.mark.parametrize("value", ["", "   "])
    def test_blank_means_no_override(self, monkeypatch, value):
        monkeypatch.setenv("APP_USER", value)

        assert config.local_user_override() is None

    def test_unset_means_no_override(self, monkeypatch):
        monkeypatch.delenv("APP_USER")

        assert config.local_user_override() is None


class TestLocalConnectionParams:
    GOOD = {"account": "acme", "user": "dev", "token": "secret", "warehouse": "WH"}

    def test_returns_the_snowflake_connection_settings(self, monkeypatch):
        monkeypatch.setattr(st, "secrets", {"connections": {"snowflake": self.GOOD}})

        assert config.local_connection_params() == self.GOOD

    def test_missing_section_explains_how_to_create_the_file(self, monkeypatch):
        monkeypatch.setattr(st, "secrets", {})

        with pytest.raises(RuntimeError, match="secrets.toml.example"):
            config.local_connection_params()

    def test_missing_file_explains_how_to_create_it(self, monkeypatch):
        class NoSecretsFile:
            def __getitem__(self, key):
                raise FileNotFoundError("no secrets.toml")

        monkeypatch.setattr(st, "secrets", NoSecretsFile())

        with pytest.raises(RuntimeError, match="secrets.toml.example"):
            config.local_connection_params()

    def test_names_every_missing_value(self, monkeypatch):
        params = {**self.GOOD, "user": "", "token": None}
        monkeypatch.setattr(st, "secrets", {"connections": {"snowflake": params}})

        with pytest.raises(RuntimeError, match="missing values for: user, token"):
            config.local_connection_params()
