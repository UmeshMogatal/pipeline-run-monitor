from pipeline_monitor.domain.models import FAILED


def table(at):
    return at.dataframe[0].value


def open_failure_ids(at) -> list[str]:
    """Run ids offered in the selectbox. Each label ends with the run id."""
    return [label.split()[-1] for label in at.selectbox(key="selected_run").options]


def choose_first_failure(at) -> str:
    # set_value takes the option itself (the run id), not the label shown for it.
    run_id = open_failure_ids(at)[0]
    at.selectbox(key="selected_run").set_value(run_id).run()
    return run_id


def test_runs_page_loads_with_all_runs(runs_page):
    assert not runs_page.exception
    assert len(table(runs_page)) == 276


def test_times_are_shown_in_ist(runs_page):
    # The running job started at 08:48 UTC, which is 14:18 in India (UTC+5:30).
    running = table(runs_page).query("status == 'running'")

    assert str(running["started_at_ist"].iloc[0]) == "2026-01-15 14:18:00"


def test_status_filter_narrows_the_table(runs_page):
    runs_page.multiselect(key="filter_statuses").set_value([FAILED]).run()

    assert set(table(runs_page)["status"]) == {FAILED}
    assert len(table(runs_page)) == 28


def test_job_and_status_filters_combine(runs_page):
    runs_page.multiselect(key="filter_jobs").set_value(["export_inventory"]).run()
    runs_page.multiselect(key="filter_statuses").set_value([FAILED]).run()

    shown = table(runs_page)
    assert set(shown["job_name"]) == {"export_inventory"}
    assert set(shown["status"]) == {FAILED}


def test_clear_filters_shows_every_run_again(runs_page):
    assert runs_page.button(key="clear_filters").disabled
    runs_page.multiselect(key="filter_statuses").set_value([FAILED]).run()

    runs_page.button(key="clear_filters").click().run()

    assert runs_page.multiselect(key="filter_statuses").value == []
    assert len(table(runs_page)) == 276
    assert runs_page.button(key="clear_filters").disabled


def test_acknowledge_needs_a_note(runs_page):
    run_id = choose_first_failure(runs_page)

    runs_page.button(key="ack_button").click().run()

    assert "Add a note" in runs_page.error[0].value
    assert run_id in open_failure_ids(runs_page)


def test_acknowledge_removes_the_run_from_open_failures(runs_page):
    run_id = choose_first_failure(runs_page)

    runs_page.text_area(key="ack_note").input("Vendor outage, next run will catch up").run()
    runs_page.button(key="ack_button").click().run()

    assert runs_page.success[0].value == f"Acknowledged {run_id}."
    assert run_id not in open_failure_ids(runs_page)
    row = table(runs_page).set_index("run_id").loc[run_id]
    assert row["acknowledged_by"] == "test.user"
    assert row["ack_note"] == "Vendor outage, next run will catch up"


def test_rerun_queues_a_run_and_disables_the_button(runs_page):
    run_id = choose_first_failure(runs_page)

    runs_page.button(key="rerun_button").click().run()

    assert f"as a rerun of {run_id}" in runs_page.success[0].value
    queued = table(runs_page).query("rerun_of == @run_id")
    assert list(queued["status"]) == ["queued"]
    assert runs_page.button(key="rerun_button").disabled
