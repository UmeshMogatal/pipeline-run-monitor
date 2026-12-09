from dataclasses import dataclass
from datetime import datetime

QUEUED = "queued"
RUNNING = "running"
SUCCEEDED = "succeeded"
FAILED = "failed"

STATUSES = (QUEUED, RUNNING, SUCCEEDED, FAILED)
ACTIVE_STATUSES = (QUEUED, RUNNING)
FINISHED_STATUSES = (SUCCEEDED, FAILED)

SCHEDULED = "schedule"


@dataclass(frozen=True)
class Run:
    """One execution of a pipeline job. Timestamps are naive UTC."""

    run_id: str
    job_name: str
    started_at: datetime
    status: str
    finished_at: datetime | None = None
    rows_loaded: int | None = None
    error_message: str | None = None
    # SCHEDULED for the scheduler, otherwise the user who asked for a rerun.
    triggered_by: str = SCHEDULED
    rerun_of: str | None = None
    acknowledged_by: str | None = None
    acknowledged_at: datetime | None = None
    ack_note: str | None = None

    @property
    def is_acknowledged(self) -> bool:
        return self.acknowledged_by is not None
