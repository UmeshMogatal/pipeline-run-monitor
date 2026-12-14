"""Generate the fictional seed data: 28 days of runs for five made-up jobs.

Writes two files from the same rows, so local and Snowflake data match:
  app/data/runs.csv            absolute times, relative to config.SEED_NOW
  deploy/sql/02_seed.sql       the same runs relative to the current UTC time

Run from the repo root:  uv run python scripts/generate_seed.py
"""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED_NOW = datetime(2026, 1, 15, 9, 0)  # keep in step with app/pipeline_monitor/config.py
# Four weeks, so the 14-day view always has 14 days before it to compare with. The two
# halves use separate random generators: adding older history leaves the latest 14 days,
# and the numbers the tests expect from them, unchanged.
RECENT_DAYS = 14
HISTORY_DAYS = 14
SLOTS = (2, 14)  # scheduler runs every job at 02:00 and 14:00 UTC

# job name, minute offset in its slot, failure rate, rows per run, minutes per run
JOBS = [
    ("ingest_orders", 0, 0.10, (18_000, 26_000), (6, 14)),
    ("ingest_customers", 5, 0.05, (900, 1_500), (2, 5)),
    ("sync_payments", 10, 0.12, (4_000, 7_000), (4, 9)),
    ("build_daily_sales", 30, 0.15, (300, 400), (10, 22)),
    ("export_inventory", 45, 0.20, (2_000, 3_000), (3, 8)),
]

ERRORS = {
    "ingest_orders": [
        "Source file orders_{d}.csv not found in landing bucket",
        "Schema mismatch: column 'order_total' expected NUMBER, got VARCHAR",
    ],
    "ingest_customers": ["API rate limit exceeded (HTTP 429) after 3 retries"],
    "sync_payments": [
        "Connection timed out after 300 s",
        "Duplicate key 'payment_id' in batch",
    ],
    "build_daily_sales": [
        "Upstream dependency ingest_orders has not succeeded today",
        "Warehouse suspended: credit quota reached",
    ],
    "export_inventory": [
        "SFTP authentication failed for user 'export_bot'",
        "Disk quota exceeded on target server",
    ],
}

ACK_NOTES = [
    "Upstream file arrived late; next scheduled run picked it up.",
    "Vendor outage confirmed, no action needed.",
    "Credentials rotated, fixed.",
]

FIELDS = [
    "run_id",
    "job_name",
    "started_at",
    "finished_at",
    "status",
    "rows_loaded",
    "error_message",
    "triggered_by",
    "rerun_of",
    "acknowledged_by",
    "acknowledged_at",
    "ack_note",
]


def build_runs() -> list[dict]:
    runs = _scheduled_runs(range(RECENT_DAYS + HISTORY_DAYS - 1, RECENT_DAYS - 1, -1), 7)
    runs += _scheduled_runs(range(RECENT_DAYS - 1, -1, -1), 42)

    # One job still running "now", so the app has an unfinished run to handle.
    runs.append(
        {
            "job_name": "build_daily_sales",
            "started_at": SEED_NOW - timedelta(minutes=12),
            "finished_at": "",
            "status": "running",
            "rows_loaded": "",
            "error_message": "",
            "triggered_by": "schedule",
            "rerun_of": "",
            "acknowledged_by": "",
            "acknowledged_at": "",
            "ack_note": "",
        }
    )
    runs.sort(key=lambda r: r["started_at"])
    for i, run in enumerate(runs, start=1):
        run["run_id"] = f"run-{i:04d}"
    return runs


def _scheduled_runs(days, seed: int) -> list[dict]:
    """Runs on the given days (counted back from SEED_NOW), oldest first."""
    rng = random.Random(seed)
    runs = []
    for day in days:
        base = (SEED_NOW - timedelta(days=day)).replace(hour=0, minute=0)
        for hour in SLOTS:
            for job, offset, fail_rate, rows, minutes in JOBS:
                started = base + timedelta(hours=hour, minutes=offset)
                finished = started + timedelta(
                    minutes=rng.randint(*minutes), seconds=rng.randint(0, 59)
                )
                if finished > SEED_NOW:
                    continue
                failed = rng.random() < fail_rate
                run = {
                    "job_name": job,
                    "started_at": started,
                    "finished_at": finished,
                    "status": "failed" if failed else "succeeded",
                    "rows_loaded": 0 if failed else rng.randint(*rows),
                    "error_message": rng.choice(ERRORS[job]).format(d=f"{started:%Y%m%d}")
                    if failed
                    else "",
                    "triggered_by": "schedule",
                    "rerun_of": "",
                    "acknowledged_by": "",
                    "acknowledged_at": "",
                    "ack_note": "",
                }
                # Older failures have mostly been dealt with, and anything older than two
                # weeks has been. The last three days are still open.
                if failed and day >= 3 and (day >= RECENT_DAYS or rng.random() < 0.7):
                    run["acknowledged_by"] = "alex.morgan"
                    run["acknowledged_at"] = finished + timedelta(hours=rng.randint(1, 6))
                    run["ack_note"] = rng.choice(ACK_NOTES)
                runs.append(run)
    return runs


def _iso(value) -> str:
    return value.isoformat(timespec="seconds") if isinstance(value, datetime) else str(value)


def write_csv(runs: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for run in runs:
            writer.writerow({k: _iso(run[k]) for k in FIELDS})


UTC_NOW_SQL = "convert_timezone('UTC', current_timestamp())::timestamp_ntz"


def _sql_literal(value) -> str:
    if value in ("", None):
        return "null"
    if isinstance(value, datetime):
        # UTC, like the app's clock, whatever timezone the session runs in.
        seconds = round((SEED_NOW - value).total_seconds())
        return f"dateadd('second', -{seconds}, {UTC_NOW_SQL})"
    if isinstance(value, int):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def write_sql(runs: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = ",\n".join("    (" + ", ".join(_sql_literal(r[k]) for k in FIELDS) + ")" for r in runs)
    path.write_text(
        "-- Generated by scripts/generate_seed.py. Do not edit by hand.\n"
        "-- Fictional data. Times are relative to when this SQL is run, in UTC.\n"
        "truncate table PIPELINE_RUNS;\n\n"
        f"insert into PIPELINE_RUNS ({', '.join(FIELDS)})\n"
        f"select * from values\n{rows};\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    data = build_runs()
    write_csv(data, ROOT / "app" / "data" / "runs.csv")
    write_sql(data, ROOT / "deploy" / "sql" / "02_seed.sql")
    failed = sum(r["status"] == "failed" for r in data)
    open_ = sum(r["status"] == "failed" and not r["acknowledged_by"] for r in data)
    print(f"{len(data)} runs, {failed} failed, {open_} open failures")
