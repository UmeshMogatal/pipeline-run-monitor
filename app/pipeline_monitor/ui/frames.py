"""Turn domain objects into DataFrames for display and download.

The table on screen and the CSV download are built from the same frame, so what the user
downloads always matches what they see.
"""

import pandas as pd

from pipeline_monitor import config
from pipeline_monitor.domain import rules
from pipeline_monitor.domain.models import Run

# Named for the timezone, so a downloaded CSV says what its times are.
STARTED = f"started_at_{config.DISPLAY_TZ.lower()}"

# Column order for the table and the CSV.
RUN_COLUMNS = [
    "run_id",
    "job_name",
    "status",
    STARTED,
    "duration_min",
    "rows_loaded",
    "triggered_by",
    "rerun_of",
    "error_message",
    "acknowledged_by",
    "ack_note",
]


def runs_frame(runs: list[Run]) -> pd.DataFrame:
    """Runs as shown and downloaded. Pass runs already in local time (rules.shift_times)."""
    return pd.DataFrame(
        [
            {
                "run_id": r.run_id,
                "job_name": r.job_name,
                "status": r.status,
                STARTED: r.started_at,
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
        # Fixes the column order, and keeps the columns even when there are no runs.
        columns=RUN_COLUMNS,
    )
