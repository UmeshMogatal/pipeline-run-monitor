"""The storage interface. Repositories are the only code that reads or writes runs.

A Protocol describes the methods a class must have, without making it inherit from
anything. The memory and Snowflake repositories both match it, so the service can use
either one. A new storage need means a new method here and on both repositories.
"""

from datetime import datetime
from typing import Protocol

from pipeline_monitor.domain.models import Run


class RunRepository(Protocol):
    """Everything the app needs from storage. Both backends implement it."""

    # Newest first.
    def list_runs(self) -> list[Run]: ...

    def add_run(self, run: Run) -> None: ...

    def acknowledge(self, run_id: str, user: str, note: str, at: datetime) -> None: ...
