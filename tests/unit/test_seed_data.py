"""Checks on the seed file itself. The app and its tests depend on its shape.

The AppTest and e2e tests expect exact numbers from app/data/runs.csv. If these fail, the
seed has changed: rerun scripts/generate_seed.py and update the expected numbers.

Run with: uv run pytest tests/unit/test_seed_data.py
"""

from pipeline_monitor import config
from pipeline_monitor.domain import rules
from pipeline_monitor.domain.models import STATUSES
from pipeline_monitor.repositories.memory import load_seed


def test_seed_loads_with_unique_ids_and_known_statuses():
    # Duplicate ids would make acknowledge and rerun hit the wrong run.
    runs = load_seed(config.SEED_FILE)

    assert len(runs) == 276
    assert len({r.run_id for r in runs}) == len(runs)
    assert {r.status for r in runs} <= set(STATUSES)


def test_seed_has_something_for_every_action():
    # Open failures to act on, a running job, and already acknowledged runs to display.
    runs = load_seed(config.SEED_FILE)

    assert len(rules.open_failures(runs)) == 5
    assert any(r.status == "running" for r in runs)
    assert any(r.is_acknowledged for r in runs)
