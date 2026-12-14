"""Browser tests: what a user sees and does, end to end.

Playwright drives a real Chromium against the app started by tests/e2e/conftest.py. It
sees what a user sees: rendered text, enabled and disabled buttons, real downloads. It
cannot read session state or the data directly, so it finds things the way a person
would: by role and label (button "Acknowledge"), and by the .st-key-<key> CSS class
Streamlit adds for each widget key when there is no good label. These tests are slower,
so they cover journeys that need a browser and leave the details to AppTest.

`page` is a fixture from pytest-playwright: a fresh browser tab for each test. Its base
URL comes from the base_url fixture, so page.goto("/") opens the app. expect(...) retries
until the condition holds or times out, which suits a page that redraws after each click.

Run with: uv run pytest tests/e2e  (add --headed --slowmo 300 to watch)
"""

import csv
import io

import pytest
from playwright.sync_api import Page, expect

# Marks every test in this file, so `pytest -m "not e2e"` can skip them.
pytestmark = pytest.mark.e2e


def open_runs(page: Page) -> None:
    """Open the app, then go to Runs through the sidebar link, as a user would."""
    page.goto("/")
    # The first page of a test session can take a few seconds while the server warms up,
    # so allow more than the 5 s default here rather than fail on a slow start.
    expect(page.get_by_role("heading", name="Overview")).to_be_visible(timeout=15_000)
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
    """Type a note into the Note text area and make sure Streamlit receives it."""
    # Found by the widget's key class, because the textarea inside it is the element to fill.
    box = page.locator(".st-key-ack_note textarea")
    box.fill(text)
    # Streamlit sends a text area's value on Ctrl+Enter or when it loses focus. Without this,
    # clicking Acknowledge straight after fill() can run the callback with the old, empty note.
    box.press("Control+Enter")


def test_overview_shows_the_metrics(page: Page):
    # The app starts and the Overview renders its numbers in a real browser.
    page.goto("/")

    expect(page.get_by_text("66 runs from")).to_be_visible()
    expect(page.get_by_test_id("stMetric").filter(has_text="Open failures")).to_contain_text("5")


def test_status_filter(page: Page):
    # Arrange
    open_runs(page)

    # Act: pick "failed" in the Status filter.
    choose_option(page, "Status", "failed")

    # Assert: the count under the table shows the filtered total.

    expect(page.get_by_text("28 of 276 runs")).to_be_visible()


def test_acknowledge_a_failure(page: Page):
    # The whole acknowledge journey: refused without a note, accepted with one.
    # Arrange: open Runs and choose the first open failure.
    open_runs(page)
    expect(page.get_by_text("Open failures")).to_be_visible()
    choose_option(page, "Failed run")

    # Act: acknowledge without a note. Assert: the rule's message appears.
    page.get_by_role("button", name="Acknowledge").click()
    expect(page.get_by_text("Add a note saying what happened")).to_be_visible()

    # Act: add a note and acknowledge again.
    enter_note(page, "Vendor outage, next run will catch up")
    page.get_by_role("button", name="Acknowledge").click()

    # Assert: a success message, and the selectbox is reset for the next failure.
    expect(page.get_by_text("Acknowledged run-")).to_be_visible()
    expect(page.locator(".st-key-selected_run")).to_contain_text("Choose a failed run")


def test_rerun_then_download_shows_the_queued_run(page: Page):
    # A download is only testable in a browser: AppTest never produces the file.
    # Arrange
    open_runs(page)
    choose_option(page, "Failed run")

    # A user can only press a button they can see. If stray CSS hides it, this test fails:
    # here, or a moment later when the button cannot be found to check it is disabled (the
    # button can show for an instant while the page redraws, before the CSS applies).
    rerun = page.get_by_role("button", name="Rerun")
    expect(rerun).to_be_visible()

    # Act: queue a rerun. Assert: the message shows and Rerun is now disabled.
    rerun.click()
    expect(page.get_by_text("as a rerun of run-")).to_be_visible()
    expect(page.get_by_role("button", name="Rerun")).to_be_disabled()

    # Act: download the CSV. expect_download waits for the file the click triggers.
    with page.expect_download() as download_info:
        page.get_by_role("button", name="Download CSV").click()
    download = download_info.value

    # Assert: the file has every run plus the new queued one, triggered by e2e.user.

    assert download.suggested_filename == "pipeline_runs.csv"
    with open(download.path(), encoding="utf-8") as f:
        rows = list(csv.DictReader(io.StringIO(f.read())))
    assert len(rows) == 277
    queued = [r for r in rows if r["status"] == "queued"]
    assert len(queued) == 1
    assert queued[0]["triggered_by"] == "e2e.user"


def test_note_box_stops_at_the_limit(page: Page):
    """The note box refuses the 501st character, so a user cannot type past the limit.

    This is a browser behaviour (Streamlit's max_chars), so only Playwright sees it. AppTest's
    text_area().input() skips the check, and the unit test only covers the rule that refuses
    a long note when Acknowledge is pressed.
    """
    # Arrange: open a failed run, so the note box is on screen.
    open_runs(page)
    choose_option(page, "Failed run")
    box = page.locator(".st-key-ack_note textarea")

    # Act: fill the box to the limit, then try to type one more character.
    box.fill("x" * 500)
    box.press("y")

    # Assert: the extra character was refused. Comparing lengths keeps the failure message
    # short ("501 == 500") instead of printing 500 x's.
    assert len(box.input_value()) == 500
