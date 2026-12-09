"""Turn domain objects into DataFrames for display and download."""

import pandas as pd

from pipeline_monitor.domain import rules
from pipeline_monitor.domain.models import Run

RUN_COLUMNS = [
    "run_id",
    "job_name",
    "status",
    "started_at",
    "duration_min",
    "rows_loaded",
    "triggered_by",
    "rerun_of",
    "error_message",
    "acknowledged_by",
    "ack_note",
]


def runs_frame(runs: list[Run]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "run_id": r.run_id,
                "job_name": r.job_name,
                "status": r.status,
                "started_at": r.started_at,
                "duration_min": rules.duration_minutes(r),
                "rows_loaded": r.rows_loaded,
                "triggered_by": r.triggered_by,
                "rerun_of": r.rerun_of,
                "error_message": r.error_message,
                "acknowledged_by": r.acknowledged_by,
                "ack_note": r.ack_note,
            }
            for r in runs
        ],
        columns=RUN_COLUMNS,
    )
