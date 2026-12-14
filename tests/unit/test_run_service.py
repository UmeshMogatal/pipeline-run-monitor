"""Unit tests for RunService: actions check the rules, then write through the repository.

The `service` fixture (tests/conftest.py) gives a service on two hand-made runs, a fixed
clock and run ids new-1, new-2 and so on, so every result is predictable. No Streamlit
and no Snowflake are involved.

Run with: uv run pytest tests/unit/test_run_service.py
"""

import pytest

from pipeline_monitor.domain.models import QUEUED
from pipeline_monitor.services.run_service import ActionError
from tests.conftest import NOW


def test_acknowledge_records_user_note_and_time(service):
    # Act: acknowledge with spaces around the note.
    service.acknowledge("run-1", "test.user", "  Vendor outage  ")

    # Assert: who, the trimmed note, and the time from the injected clock.
    run = service.get("run-1")
    assert run.acknowledged_by == "test.user"
    assert run.ack_note == "Vendor outage"
    assert run.acknowledged_at == NOW


def test_acknowledge_without_note_changes_nothing(service):
    # A refused action raises ActionError and leaves the data as it was.
    with pytest.raises(ActionError, match="Add a note"):
        service.acknowledge("run-1", "test.user", "")

    assert not service.get("run-1").is_acknowledged


def test_rerun_queues_a_linked_run(service):
    # The new run is queued, linked to the failure and credited to the user who asked.
    new_run = service.rerun("run-1", "test.user")

    assert new_run.run_id == "new-1"
    assert new_run.status == QUEUED
    assert new_run.rerun_of == "run-1"
    assert new_run.triggered_by == "test.user"
    assert new_run.started_at == NOW
    assert new_run in service.runs()


def test_second_rerun_is_refused_while_first_is_queued(service):
    # Arrange: one rerun already queued.
    service.rerun("run-1", "test.user")

    # Act and assert: the second is refused, and only one new run was added (2 + 1).
    with pytest.raises(ActionError, match="already queued"):
        service.rerun("run-1", "test.user")
    assert len(service.runs()) == 3


def test_unknown_run(service):
    # A stale or made-up run id gives a readable error, not a crash.
    with pytest.raises(ActionError, match="not found"):
        service.get("run-404")
