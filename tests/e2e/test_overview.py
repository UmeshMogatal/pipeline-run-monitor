"""Browser tests for the Overview page: what only a real browser can show."""

import re

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e


def metric(page: Page, label: str):
    return page.get_by_test_id("stMetric").filter(has_text=label)


def test_switching_to_14_days_updates_the_metrics(page: Page):
    page.goto("/")
    expect(metric(page, "Runs")).to_contain_text("66")

    page.locator(".st-key-overview_window").get_by_text("14 days").click()

    expect(metric(page, "Runs")).to_contain_text("136")
    # Open failures do not depend on the window.
    expect(metric(page, "Open failures")).to_contain_text("5")


def test_failures_chart_is_drawn(page: Page):
    page.goto("/")

    expect(page.get_by_text("Failures per day")).to_be_visible()
    chart = page.get_by_test_id("stVegaLiteChart")
    expect(chart).to_be_visible()
    # Vega draws into a canvas or SVG. An empty or collapsed chart has no size.
    drawing = chart.locator("canvas, svg").first
    expect(drawing).to_be_visible()
    box = drawing.bounding_box()
    assert box is not None and box["width"] > 100 and box["height"] > 100
    # The chart's accessible description lists its axis labels: one bar per day, 7 days to today.
    labels = chart.get_by_role("img").filter(has_text=re.compile(r"Fri 09.*Thu 15"))
    expect(labels).to_be_visible()
    expect(page.get_by_test_id("stException")).to_have_count(0)


def test_needs_attention_links_to_the_runs_page(page: Page):
    page.goto("/")
    expect(page.get_by_text("Needs attention")).to_be_visible()
    expect(page.get_by_text("No open failures.")).to_have_count(0)

    page.get_by_role("link", name="Handle failures").click()

    expect(page).to_have_url(re.compile(r"/runs$"))
    expect(page.get_by_role("button", name="Download CSV")).to_be_visible()


def test_jobs_table_is_drawn(page: Page):
    page.goto("/")
    expect(page.get_by_text("Jobs", exact=True)).to_be_visible()
    table = page.get_by_test_id("stDataFrame")
    expect(table).to_be_visible()

    # The grid draws its cells on a canvas, so the job names are not in the page and cannot
    # be found by text. The rows are checked in tests/apptest/test_overview_page.py. A browser
    # can only confirm that the grid was drawn at a real size.
    canvas = table.locator("canvas").first
    expect(canvas).to_be_visible()
    box = canvas.bounding_box()
    assert box is not None and box["width"] > 300 and box["height"] > 100
    expect(page.get_by_test_id("stException")).to_have_count(0)
