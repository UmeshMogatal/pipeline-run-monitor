import uuid
from collections.abc import Callable
from datetime import datetime

from pipeline_monitor.domain import rules
from pipeline_monitor.domain.models import QUEUED, Run
from pipeline_monitor.repositories.base import RunRepository


class ActionError(Exception):
    """An action the user asked for is not allowed. The message is shown to them."""


def _new_run_id() -> str:
    return f"run-{uuid.uuid4().hex[:8]}"


class RunService:
    """The actions the app offers. Checks the rules, then calls the repository."""

    def __init__(
        self,
        repository: RunRepository,
        clock: Callable[[], datetime],
        new_run_id: Callable[[], str] = _new_run_id,
    ):
        self._repo = repository
        self._clock = clock
        self._new_run_id = new_run_id

    def now(self) -> datetime:
        return self._clock()

    def runs(self) -> list[Run]:
        return self._repo.list_runs()

    def get(self, run_id: str) -> Run:
        for run in self._repo.list_runs():
            if run.run_id == run_id:
                return run
        raise ActionError(f"Run {run_id} was not found.")

    def acknowledge(self, run_id: str, user: str, note: str) -> None:
        run = self.get(run_id)
        blocker = rules.acknowledge_blocker(run, note)
        if blocker:
            raise ActionError(blocker)
        self._repo.acknowledge(run_id, user, note.strip(), self._clock())

    def rerun(self, run_id: str, user: str) -> Run:
        run = self.get(run_id)
        blocker = rules.rerun_blocker(run, self._repo.list_runs())
        if blocker:
            raise ActionError(blocker)
        new_run = Run(
            run_id=self._new_run_id(),
            job_name=run.job_name,
            started_at=self._clock(),
            status=QUEUED,
            triggered_by=user,
            rerun_of=run.run_id,
        )
        self._repo.add_run(new_run)
        return new_run
