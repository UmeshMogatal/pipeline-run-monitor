from pipeline_monitor import config
from pipeline_monitor.repositories.memory import MemoryRunRepository
from pipeline_monitor.services.run_service import RunService


def build_service() -> RunService:
    """Wire the service to the backend chosen by config."""
    if config.backend() == config.SNOWFLAKE:
        from pipeline_monitor.repositories.snowflake import SnowflakeRunRepository

        session = config.active_session()
        if session is None:
            from snowflake.snowpark import Session

            session = Session.builder.configs(config.local_connection_params()).getOrCreate()
        repository = SnowflakeRunRepository(session)
    else:
        repository = MemoryRunRepository.from_seed(config.SEED_FILE)
    return RunService(repository, clock=config.now)
