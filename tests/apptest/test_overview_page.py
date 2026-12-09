def metric(at, label):
    return next(m for m in at.metric if m.label == label)


def test_overview_loads_without_errors(overview):
    assert not overview.exception
    assert overview.title[0].value == "Overview"


def test_metrics_for_the_last_7_days(overview):
    assert metric(overview, "Runs").value == "66"
    assert metric(overview, "Success rate").value == "89%"
    assert metric(overview, "Open failures").value == "5"


def test_switching_to_14_days_counts_more_runs(overview):
    overview.button_group[0].set_value(["14 days"]).run()

    assert metric(overview, "Runs").value == "136"


def test_jobs_table_has_one_row_per_job(overview):
    jobs = overview.dataframe[0].value

    assert sorted(jobs["job"]) == [
        "build_daily_sales",
        "export_inventory",
        "ingest_customers",
        "ingest_orders",
        "sync_payments",
    ]
