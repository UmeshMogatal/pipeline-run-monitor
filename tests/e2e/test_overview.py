"""Browser tests for the Overview page: what only a real browser can show."""

import re

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e

# Streamlit draws tables with a 35 px header and 35 px rows.
ROW_HEIGHT = 35


def metric(page: Page, label: str):
    return page.get_by_test_id("stMetric").filter(has_text=label)


def test_switching_to_14_days_updates_the_metrics(page: Page):
    page.goto("/")
    expect(page.get_by_text("66 runs from")).to_be_visible()
    expect(metric(page, "Failed runs")).to_contain_text("7")

    page.locator(".st-key-overview_window").get_by_text("14 days").click()

    expect(page.get_by_text("136 runs from")).to_be_visible()
    expect(metric(page, "Failed runs")).to_contain_text("12")
    # Open failures do not depend on the window.
    expect(metric(page, "Open failures")).to_contain_text("5")


def test_headline_cards_line_up(page: Page):
    page.goto("/")
    cards = page.get_by_test_id("stMetric")
    expect(cards).to_have_count(4)

    # Only a browser knows where things end up. Uneven cards look broken on a projector.
    boxes = [cards.nth(i).bounding_box() for i in range(4)]
    assert len({round(b["y"]) for b in boxes}) == 1
    assert len({round(b["height"]) for b in boxes}) == 1


def test_runs_chart_is_drawn(page: Page):
    page.goto("/")

    expect(page.get_by_text("Runs per day")).to_be_visible()
    chart = page.get_by_test_id("stVegaLiteChart")
    expect(chart).to_be_visible()
    # Vega draws into a canvas or SVG. An empty or collapsed chart has no size.
    drawing = chart.locator("canvas, svg").first
    expect(drawing).to_be_visible()
    box = drawing.bounding_box()
    assert box is not None and box["width"] > 300 and box["height"] > 200
    # The chart's accessible description lists its axis labels: one bar per day, 7 days to today.
    labels = chart.get_by_role("img").filter(has_text=re.compile(r"Fri 09.*Thu 15"))
    expect(labels).to_be_visible()
    expect(page.get_by_test_id("stException")).to_have_count(0)


def test_review_opens_the_failure_on_the_runs_page(page: Page):
    page.goto("/")
    expect(page.get_by_text("Needs attention")).to_be_visible()

    page.locator(".st-key-review_run-0274").get_by_role("button").click()

    expect(page).to_have_url(re.compile(r"/runs$"))
    # A selectbox shows its choice in its accessible name, not in the input's value.
    expect(page.get_by_role("combobox", name=re.compile(r"Selected .*run-0274"))).to_be_visible()
    expect(page.get_by_role("button", name="Acknowledge")).to_be_visible()


def test_clicking_a_job_opens_its_runs(page: Page):
    page.goto("/")
    table = page.get_by_test_id("stDataFrame")
    expect(table).to_be_visible()
    expect(table.locator("canvas").first).to_be_visible()

    # The grid is a canvas: its rows are not elements, so this clicks a position. A position
    # click does not scroll, and the table is below the fold, so bring it into view first.
    # Jobs are sorted by name, so the first row is build_daily_sales, with 56 runs in all.
    table.scroll_into_view_if_needed()
    box = table.bounding_box()
    page.mouse.click(box["x"] + 60, box["y"] + ROW_HEIGHT * 1.5)

    expect(page).to_have_url(re.compile(r"/runs$"))
    expect(page.get_by_text("56 of 276 runs")).to_be_visible()
    expect(page.get_by_role("button", name="Clear filters")).to_be_enabled()
