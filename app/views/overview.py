"""Overview page: headline numbers, runs per day, open failures and a table of jobs.

Streamlit runs this script from top to bottom on every interaction (choosing a window,
clicking a button, selecting a cell), and redraws the page from the result. So the code
reads like a report: fetch the runs, work out the numbers with domain.rules, draw them.
The page holds no logic of its own, which keeps it short and leaves the rules to the fast
unit tests. tests/apptest/test_overview_page.py checks what it draws.

Every widget has a key=. The key keeps the widget's value in session state across reruns,
lets other code set that value, and gives tests a stable handle: AppTest looks widgets up
by key, and Playwright can use the .st-key-<key> CSS class Streamlit adds.
"""

import altair as alt
import pandas as pd
import streamlit as st

from pipeline_monitor import config
from pipeline_monitor.domain import rules
from pipeline_monitor.domain.models import FAILED, QUEUED, RUNNING, SUCCEEDED
from pipeline_monitor.ui.components import STATUS_CHART_COLOR, days_label, style_status
from pipeline_monitor.ui.state import get_service, open_runs_page

WINDOWS = {"7 days": 7, "14 days": 14}
KPI_HEIGHT = 168
PANEL_HEIGHT = 400
# Bottom to top in the stacked bars: failures first, so they sit on the axis and read easily.
STACK_ORDER = [FAILED, RUNNING, QUEUED, SUCCEEDED]


def _short(text: str | None, limit: int = 40) -> str:
    """The error message cut to fit one line in the Needs attention list."""
    text = text or "No error message recorded."
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


service = get_service()
# Everything on this page is in local time (IST), so days start at local midnight. The shift
# is for display only: the stored data and the service stay in UTC.
now = service.now() + config.DISPLAY_OFFSET
all_runs = rules.shift_times(service.runs(), config.DISPLAY_OFFSET)

# Title on the left, window picker on the right.
with st.container(horizontal=True, vertical_alignment="bottom"):
    with st.container(gap=None):
        st.title("Overview", anchor=False)
        # A placeholder: the caption needs the run count, which depends on the window chosen
        # below, so it is filled in further down but still shows under the title.
        caption = st.empty()
    window = st.segmented_control(
        "Window",
        list(WINDOWS),
        default="7 days",
        key="overview_window",
        label_visibility="collapsed",
        width="content",
    )

# A segmented control returns None when the user clicks the selected option off again.
days = WINDOWS[window or "7 days"]
start, end, prev_start, prev_end = rules.window_bounds(now.date(), days)
recent = rules.runs_between(all_runs, start, end)
previous = rules.runs_between(all_runs, prev_start, prev_end)
caption.caption(
    f"{len(recent)} runs from {start:%d %b} to {end:%d %b}, compared with the {days} days before."
    f" Times in {config.DISPLAY_TZ}."
)

if not recent:
    st.info("No runs in this window.", icon=":material/info:")
    # st.stop() ends this run of the script here, so nothing below is drawn.
    st.stop()

open_now = rules.open_failures(all_runs)
vs = f"vs previous {days} days"

# One point per day in the window for every card, so the trend lines all cover the same days.
# A day with no finished run has no rate or duration: it repeats the day before it.
trend = pd.DataFrame(rules.daily_trend(recent, start, end)).ffill().bfill()
trend_help = f"The line shows each day of the {days}, oldest on the left."

# Headline numbers, each compared with the window before it, with a daily trend line.
rate, prev_rate = rules.success_rate(recent), rules.success_rate(previous)
failed, prev_failed = rules.failed_count(recent), rules.failed_count(previous)
avg, prev_avg = rules.average_duration(recent), rules.average_duration(previous)
oldest = max((rules.days_open(r, now) for r in open_now), default=None)

# The deltas compare with the previous window and are left out when there is nothing to
# compare with. Open failures has no trend line: it counts failures from any date.
k1, k2, k3, k4 = st.columns(4)
k1.metric(
    "Success rate",
    "n/a" if rate is None else f"{rate:.0%}",
    delta=None
    if rate is None or prev_rate is None
    else f"{(rate - prev_rate) * 100:+.1f} pts {vs}",
    chart_data=(trend["success_rate"] * 100).tolist(),
    chart_type="area",
    border=True,
    height=KPI_HEIGHT,
    help=f"Share of finished runs that succeeded, against the {days} days before. {trend_help}",
)
k2.metric(
    "Failed runs",
    failed,
    delta=f"{failed - prev_failed:+d} {vs}" if previous else None,
    # inverse: more failures is bad, so an increase shows in red.
    delta_color="inverse",
    chart_data=trend["failed"].tolist(),
    chart_type="bar",
    border=True,
    height=KPI_HEIGHT,
    help=f"Failed runs in the window, acknowledged or not. Bars: failures per day. {trend_help}",
)
k3.metric(
    "Open failures",
    len(open_now),
    delta="All clear" if oldest is None else f"Oldest: {days_label(oldest)}",
    delta_color="off",
    delta_arrow="off",
    border=True,
    height=KPI_HEIGHT,
    help="Failed runs nobody has acknowledged yet, from any date.",
)
k4.metric(
    "Average duration",
    "n/a" if avg is None else f"{avg} min",
    delta=None if avg is None or prev_avg is None else f"{avg - prev_avg:+.1f} min {vs}",
    delta_color="inverse",
    chart_data=trend["avg_duration_min"].tolist(),
    chart_type="line",
    border=True,
    height=KPI_HEIGHT,
    help=f"Average time from start to finish. Slower than before shows in red. {trend_help}",
)

chart_col, attention_col = st.columns([2, 1])

# Stacked bars: one bar per day, split by status. The counts come from rules.daily_outcomes,
# which has a row for every day and status, so a day with no runs still gets its place.
with chart_col.container(border=True, height=PANEL_HEIGHT):
    st.markdown("**Runs per day**")
    outcomes = pd.DataFrame(
        rules.daily_outcomes(recent, start, end), columns=["day", "status", "runs"]
    )
    outcomes["label"] = outcomes["day"].map(lambda d: f"{d:%a %d}")
    outcomes["order"] = outcomes["status"].map(STACK_ORDER.index)
    outcomes["status_label"] = outcomes["status"].str.capitalize()
    chart = (
        alt.Chart(outcomes)
        .mark_bar(width={"band": 0.7})
        .encode(
            # sort=None keeps the days in date order rather than sorting the labels as text.
            x=alt.X("label:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("runs:Q", title=None, axis=alt.Axis(tickMinStep=1, format="d")),
            color=alt.Color(
                "status_label:N",
                title=None,
                scale=alt.Scale(
                    domain=[s.capitalize() for s in STACK_ORDER],
                    range=[STATUS_CHART_COLOR[s] for s in STACK_ORDER],
                ),
                legend=alt.Legend(orient="bottom", direction="horizontal"),
            ),
            order=alt.Order("order:Q"),
            tooltip=[
                alt.Tooltip("day:T", title="Day", format="%a %d %b"),
                alt.Tooltip("status_label:N", title="Status"),
                alt.Tooltip("runs:Q", title="Runs"),
            ],
        )
        # Leaves room in the panel for the heading and the legend.
        .properties(height=PANEL_HEIGHT - 85)
    )
    st.altair_chart(chart, width="stretch")

with attention_col.container(border=True, height=PANEL_HEIGHT):
    with st.container(horizontal=True, vertical_alignment="center"):
        st.markdown(f"**Needs attention** :red-badge[{len(open_now)}]")
        st.space("stretch")
        # st.button returns True only in the run straight after the click. open_runs_page
        # stores the filters, then st.switch_page ends this run and opens the Runs page.
        if st.button(
            "All failures", key="attention_all", type="tertiary", icon=":material/list_alt:"
        ):
            open_runs_page(statuses=[FAILED])
    if not open_now:
        st.caption("No open failures. Every failed run has been acknowledged.")
    for run in open_now:
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            with st.container(gap=None):
                st.markdown(f"**{run.job_name}** :gray[· {days_label(rules.days_open(run, now))}]")
                st.caption(_short(run.error_message))
            # One button per failure, so the key includes the run id to keep keys unique.
            if st.button(
                "Review",
                key=f"review_{run.run_id}",
                icon=":material/arrow_forward:",
                help=f"Open {run.run_id} on the Runs page to acknowledge it or queue a rerun.",
            ):
                open_runs_page(run_id=run.run_id)

with st.container(border=True):
    st.markdown("**Jobs**")
    st.caption("Click a job to see its runs.")
    jobs = pd.DataFrame(rules.job_summary(recent))
    # ProgressColumn below shows 0 to 100, not a fraction.
    jobs["success_rate"] = jobs["success_rate"] * 100
    # on_select="rerun" makes a click on a cell rerun the script, and st.dataframe then
    # returns the selection, which drives the drill-down below.
    event = st.dataframe(
        style_status(jobs, "last_status"),
        hide_index=True,
        width="stretch",
        on_select="rerun",
        selection_mode="single-cell",
        key="jobs_table",
        column_order=[
            "job",
            "last_status",
            "last_started_at",
            "success_rate",
            "runs",
            "failed",
            "avg_duration_min",
            "durations",
        ],
        column_config={
            "job": "Job",
            "last_status": "Last status",
            "last_started_at": st.column_config.DatetimeColumn(
                f"Last run ({config.DISPLAY_TZ})", format="D MMM, HH:mm"
            ),
            "success_rate": st.column_config.ProgressColumn(
                "Success rate", min_value=0, max_value=100, format="%.0f%%"
            ),
            "runs": st.column_config.NumberColumn("Runs"),
            "failed": st.column_config.NumberColumn("Failed"),
            "avg_duration_min": st.column_config.NumberColumn("Avg duration", format="%.1f min"),
            "durations": st.column_config.LineChartColumn("Duration per run", y_min=0),
        },
    )
    # Any cell in a row picks that row's job, whichever column was clicked.
    if event.selection.cells:
        row, _column = event.selection.cells[0]
        open_runs_page(jobs=[jobs.iloc[row + 1]["job"]])
