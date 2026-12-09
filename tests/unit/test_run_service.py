import pytest

from pipeline_monitor.domain.models import QUEUED
from pipeline_monitor.services.run_service import ActionError
from tests.conftest import NOW


def test_acknowledge_records_user_note_and_time(service):
    service.acknowledge("run-1", "test.user", "  Vendor outage  ")

    run = service.get("run-1")
    assert run.acknowledged_by == "test.user"
    assert run.ack_note == "Vendor outage"
    assert run.acknowledged_at == NOW


def test_acknowledge_without_note_changes_nothing(service):
    with pytest.raises(ActionError, match="Add a note"):
        service.acknowledge("run-1", "test.user", "")

    assert not service.get("run-1").is_acknowledged


def test_rerun_queues_a_linked_run(service):
    new_run = service.rerun("run-1", "test.user")

    assert new_run.run_id == "new-1"
    assert new_run.status == QUEUED
    assert new_run.rerun_of == "run-1"
    assert new_run.triggered_by == "test.user"
    assert new_run.started_at == NOW
    assert new_run in service.runs()


def test_second_rerun_is_refused_while_first_is_queued(service):
    service.rerun("run-1", "test.user")

    with pytest.raises(ActionError, match="already queued"):
        service.rerun("run-1", "test.user")
    assert len(service.runs()) == 3


def test_unknown_run(service):
    with pytest.raises(ActionError, match="not found"):
        service.get("run-404")
