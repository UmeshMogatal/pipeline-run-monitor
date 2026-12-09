"""Checks on the seed file itself. The app and its tests depend on its shape."""

from pipeline_monitor import config
from pipeline_monitor.domain import rules
from pipeline_monitor.domain.models import STATUSES
from pipeline_monitor.repositories.memory import load_seed


def test_seed_loads_with_unique_ids_and_known_statuses():
    runs = load_seed(config.SEED_FILE)

    assert len(runs) == 136
    assert len({r.run_id for r in runs}) == len(runs)
    assert {r.status for r in runs} <= set(STATUSES)


def test_seed_has_something_for_every_action():
    runs = load_seed(config.SEED_FILE)

    assert len(rules.open_failures(runs)) == 5
    assert any(r.status == "running" for r in runs)
    assert any(r.is_acknowledged for r in runs)
