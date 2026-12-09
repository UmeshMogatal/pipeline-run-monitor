from datetime import datetime
from typing import Protocol

from pipeline_monitor.domain.models import Run


class RunRepository(Protocol):
    """Everything the app needs from storage. Both backends implement it."""

    def list_runs(self) -> list[Run]: ...

    def add_run(self, run: Run) -> None: ...

    def acknowledge(self, run_id: str, user: str, note: str, at: datetime) -> None: ...
