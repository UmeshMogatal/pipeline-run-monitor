"""The data the app works with: a pipeline run and its possible statuses.

Plain Python with no Streamlit or Snowflake imports, so every layer (rules, services,
repositories, pages and tests) can share it.
"""

from dataclasses import dataclass
from datetime import datetime

# Status values as stored in the table and the seed CSV. Use these names, not raw strings,
# so a typo is an import error rather than a silent mismatch.
QUEUED = "queued"
RUNNING = "running"
SUCCEEDED = "succeeded"
FAILED = "failed"

STATUSES = (QUEUED, RUNNING, SUCCEEDED, FAILED)
ACTIVE_STATUSES = (QUEUED, RUNNING)
FINISHED_STATUSES = (SUCCEEDED, FAILED)

SCHEDULED = "schedule"


# frozen=True: a Run cannot be changed in place. Code that "changes" one builds a new copy
# with dataclasses.replace, which keeps the memory backend and the tests predictable.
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
