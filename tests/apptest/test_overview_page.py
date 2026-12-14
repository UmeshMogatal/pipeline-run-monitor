"""AppTest tests for the Overview page: what it draws and how its widgets behave.

AppTest runs the real page script in this process, with no browser. It can read every
element the script drew (titles, captions, metrics, dataframes, buttons) and set widget
values or click buttons. It cannot see layout, CSS, charts as pixels, downloads or real
navigation in a browser; tests/e2e covers those.

The pattern in every test: change a widget with set_value or click, then call .run(). The
change is only recorded until .run() executes the script again, the way a browser rerun
would, and only then does `at` show the new page.

Expected numbers come from the seed data with the clock pinned by tests/conftest.py.

Run with: uv run pytest tests/apptest
"""

from pipeline_monitor.domain.models import FAILED
from tests.apptest.conftest import open_page


def metric(at, label):
    """The metric card with this label. Looking up by label keeps tests readable."""
    return next(m for m in at.metric if m.label == label)


def click(at, key):
    """Click a button on the Overview and rerun the script.

    AppTest quirk: on a rerun it reads a single-select segmented control's stored value as a
    list and fails. Setting the window first gives it a list, so other widgets can be clicked.
    The browser has no such problem; this is only a workaround for AppTest.
    """
    at.button_group(key="overview_window").set_value(["7 days"])
    return at.button(key=key).click().run()


def test_overview_loads_without_errors(overview):
    # The cheapest smoke test: catches any exception the page raises while drawing.
    assert not overview.exception
    assert overview.title[0].value == "Overview"


def test_metrics_for_the_last_7_days(overview):
    # The default window's headline numbers match the seed. Catches a wrong window or rule.
    assert "66 runs" in overview.caption[0].value
    assert metric(overview, "Success rate").value == "89%"
    assert metric(overview, "Failed runs").value == "7"
    assert metric(overview, "Open failures").value == "5"


def test_metrics_compare_with_the_window_before(overview):
    # 7 failures this week against 5 the week before: two more, shown in red.
    assert metric(overview, "Failed runs").delta == "+2 vs previous 7 days"
    assert metric(overview, "Success rate").delta.endswith("pts vs previous 7 days")


def test_the_14_day_view_also_has_a_comparison(overview):
    # The seed has 28 days, so the 14 days before the window are there too.
    # Act: pick 14 days. A segmented control is a button_group in AppTest, set with a list.
    overview.button_group[0].set_value(["14 days"]).run()

    # Assert: the delta now compares with the 14 days before.

    assert metric(overview, "Failed runs").delta.endswith("vs previous 14 days")


def test_switching_to_14_days_counts_more_runs(overview):
    # Act: widen the window to 14 days and rerun the script.
    overview.button_group[0].set_value(["14 days"]).run()

    # Assert: the counts cover the wider window.
    assert "136 runs" in overview.caption[0].value
    assert metric(overview, "Failed runs").value == "12"
    # Open failures do not depend on the window.
    assert metric(overview, "Open failures").value == "5"


def test_needs_attention_lists_every_open_failure(overview):
    # One Review button per open failure. The keys are review_<run id>, so filter on that.
    review_buttons = [b for b in overview.button if b.key and b.key.startswith("review_")]

    assert len(review_buttons) == 5


def test_review_opens_that_failure_on_the_runs_page(overview):
    # Protects the drill-down: Review must land on Runs with that failure already chosen.
    # Act: click Review for one failure.
    click(overview, "review_run-0274")

    # Assert: AppTest followed st.switch_page, so `overview` now shows the Runs page.
    assert overview.title[0].value == "Runs"
    assert overview.selectbox(key="selected_run").value == "run-0274"


def test_all_failures_opens_runs_filtered_to_failed(overview):
    # Act: click All failures in the Needs attention panel.
    click(overview, "attention_all")

    # Assert: the Runs page opened with the status filter preset to failed.
    assert overview.title[0].value == "Runs"
    assert overview.multiselect(key="filter_statuses").value == [FAILED]
    assert len(overview.dataframe[0].value) == 28


def test_jobs_table_has_one_row_per_job(overview):
    # .value is the DataFrame behind the table, so tests can check its rows directly.
    jobs = overview.dataframe[0].value

    assert sorted(jobs["job"]) == [
        "build_daily_sales",
        "export_inventory",
        "ingest_customers",
        "ingest_orders",
        "sync_payments",
    ]
    assert jobs["runs"].sum() == 66


def test_a_window_with_no_runs_says_so(monkeypatch):
    # Seed data ages: weeks after it was loaded, the last 7 days can be empty.
    # Arrange: move the clock weeks past the seed. Set before open_page, because the app
    # reads APP_NOW while it runs.
    monkeypatch.setenv("APP_NOW", "2026-03-01T09:00:00")

    # Act
    at = open_page()

    # Assert: a friendly message and no metric cards, rather than an error.
    assert not at.exception
    assert at.info[0].value == "No runs in this window."
    assert not at.metric


def test_card_trends_have_one_point_per_day_of_the_window(overview):
    # Each trend line must cover the whole window, even days with no finished runs. Catches a
    # trend that skips quiet days and so shows fewer points than the window has days.
    for days in (7, 14):
        overview.button_group(key="overview_window").set_value([f"{days} days"]).run()

        # The chart data is not exposed directly, so read it from the underlying message.
        lengths = {m.label: len(m.proto.chart_data) for m in overview.metric}

        assert lengths == {
            "Success rate": days,
            "Failed runs": days,
            "Open failures": 0,
            "Average duration": days,
        }
