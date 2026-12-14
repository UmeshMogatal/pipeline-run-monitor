"""Builds the RunService with the right storage behind it.

This is the one place that decides between the memory and Snowflake backends, so pages
and tests never need to know which one they are using.
"""

from pipeline_monitor import config
from pipeline_monitor.repositories.memory import MemoryRunRepository
from pipeline_monitor.services.run_service import RunService


def build_service() -> RunService:
    """Wire the service to the backend chosen by config."""
    if config.backend() == config.SNOWFLAKE:
        # Imported here, not at the top, so the memory backend and the tests run without the
        # Snowflake packages installed.
        from pipeline_monitor.repositories.snowflake import SnowflakeRunRepository

        # Inside Streamlit in Snowflake a session already exists. Running locally against
        # Snowflake, we open one with the credentials in secrets.toml.
        session = config.active_session()
        if session is None:
            from snowflake.snowpark import Session

            session = Session.builder.configs(config.local_connection_params()).getOrCreate()
        repository = SnowflakeRunRepository(session)
    else:
        repository = MemoryRunRepository.from_seed(config.SEED_FILE)
    # The clock is passed in rather than read inside the service, so tests can pin the time.
    return RunService(repository, clock=config.now)
