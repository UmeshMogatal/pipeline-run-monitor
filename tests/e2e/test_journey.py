"""Browser tests: what a user sees and does, end to end."""

import csv
import io

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e


def open_runs(page: Page) -> None:
    page.goto("/")
    expect(page.get_by_role("heading", name="Overview")).to_be_visible()
    page.get_by_role("link", name="Runs").click()
    # The download button renders near the end of the page, so the page has finished. The
    # first visit to Runs in a session builds the whole table, so allow more than the 5 s default.
    expect(page.get_by_role("button", name="Download CSV")).to_be_visible(timeout=15_000)


def choose_option(page: Page, label: str, option: str | None = None) -> None:
    """Open a selectbox or multiselect by its label and click an option (the first if None)."""
    box = page.get_by_role("combobox", name=label)
    box.click()
    options = page.get_by_role("option")
    target = options.first if option is None else options.filter(has_text=option).first
    expect(target).to_be_visible()
    target.click()
    # A multiselect stays open after a pick; close it so it doesn't cover the page.
    if box.get_attribute("aria-expanded") == "true":
        page.keyboard.press("Escape")


def enter_note(page: Page, text: str) -> None:
    box = page.locator(".st-key-ack_note textarea")
    box.fill(text)
    # Streamlit sends a text area's value on Ctrl+Enter or when it loses focus.
    box.press("Control+Enter")


def test_overview_shows_the_metrics(page: Page):
    page.goto("/")

    expect(page.get_by_text("66 runs from")).to_be_visible()
    expect(page.get_by_test_id("stMetric").filter(has_text="Open failures")).to_contain_text("5")


def test_status_filter(page: Page):
    open_runs(page)

    choose_option(page, "Status", "failed")

    expect(page.get_by_text("28 of 276 runs")).to_be_visible()


def test_acknowledge_a_failure(page: Page):
    open_runs(page)
    expect(page.get_by_text("Open failures")).to_be_visible()
    choose_option(page, "Failed run")

    page.get_by_role("button", name="Acknowledge").click()
    expect(page.get_by_text("Add a note saying what happened")).to_be_visible()

    enter_note(page, "Vendor outage, next run will catch up")
    page.get_by_role("button", name="Acknowledge").click()

    expect(page.get_by_text("Acknowledged run-")).to_be_visible()
    expect(page.locator(".st-key-selected_run")).to_contain_text("Choose a failed run")


def test_rerun_then_download_shows_the_queued_run(page: Page):
    open_runs(page)
    choose_option(page, "Failed run")

    page.get_by_role("button", name="Rerun").click()
    expect(page.get_by_text("as a rerun of run-")).to_be_visible()
    expect(page.get_by_role("button", name="Rerun")).to_be_disabled()

    with page.expect_download() as download_info:
        page.get_by_role("button", name="Download CSV").click()
    download = download_info.value

    assert download.suggested_filename == "pipeline_runs.csv"
    with open(download.path(), encoding="utf-8") as f:
        rows = list(csv.DictReader(io.StringIO(f.read())))
    assert len(rows) == 277
    queued = [r for r in rows if r["status"] == "queued"]
    assert len(queued) == 1
    assert queued[0]["triggered_by"] == "e2e.user"
