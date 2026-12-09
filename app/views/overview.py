import altair as alt
import pandas as pd
import streamlit as st

from pipeline_monitor.domain import rules
from pipeline_monitor.ui.components import page_header, status_badge
from pipeline_monitor.ui.state import get_service

WINDOWS = {"7 days": 7, "14 days": 14}

page_header("Overview", "How the scheduled pipelines have been running.")

service = get_service()
today = service.now().date()
all_runs = service.runs()

window = st.segmented_control(
    "Window", list(WINDOWS), default="7 days", key="overview_window", label_visibility="collapsed"
)
days = WINDOWS[window or "7 days"]
start, end, prev_start, prev_end = rules.window_bounds(today, days)
recent = rules.runs_between(all_runs, start, end)
previous = rules.runs_between(all_runs, prev_start, prev_end)

if not recent:
    st.info("No runs in this window.", icon=":material/info:")
    st.stop()

rate = rules.success_rate(recent)
prev_rate = rules.success_rate(previous)
avg = rules.average_duration(recent)
open_now = rules.open_failures(all_runs)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Runs", len(recent), border=True)
c2.metric(
    "Success rate",
    "n/a" if rate is None else f"{rate:.0%}",
    delta=None if rate is None or prev_rate is None else f"{(rate - prev_rate) * 100:+.1f} pts",
    border=True,
    help=f"Compared with the {days} days before.",
)
c3.metric("Open failures", len(open_now), border=True, help="Failed runs not yet acknowledged.")
c4.metric("Average duration", "n/a" if avg is None else f"{avg} min", border=True)

left, right = st.columns([2, 1])
with left.container(border=True, height=360):
    st.markdown("**Failures per day**")
    failures = pd.DataFrame(rules.failures_by_day(recent, start, end), columns=["day", "failures"])
    failures["label"] = failures["day"].map(lambda d: f"{d:%a %d}")
    chart = (
        alt.Chart(failures)
        .mark_bar(color="#D92D43", cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X("label:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("failures:Q", title=None, axis=alt.Axis(tickMinStep=1, format="d")),
            tooltip=[alt.Tooltip("day:T", format="%d %b %Y"), "failures:Q"],
        )
        .properties(height=290)
    )
    st.altair_chart(chart, width="stretch")

with right.container(border=True, height=360):
    st.markdown("**Needs attention**")
    if not open_now:
        st.caption("No open failures.")
    for run in open_now[:5]:
        with st.container(horizontal=True, vertical_alignment="center"):
            status_badge(run.status)
            st.markdown(f"**{run.job_name}**  \n{run.started_at:%d %b, %H:%M}")
    if len(open_now) > 5:
        st.caption(f"and {len(open_now) - 5} more")
    st.page_link("views/runs.py", label="Handle failures", icon=":material/arrow_forward:")

with st.container(border=True):
    st.markdown("**Jobs**")
    jobs = pd.DataFrame(rules.job_summary(recent))
    jobs["success_rate"] = jobs["success_rate"] * 100
    st.dataframe(
        jobs,
        hide_index=True,
        width="stretch",
        column_config={
            "job": "Job",
            "runs": st.column_config.NumberColumn("Runs"),
            "success_rate": st.column_config.ProgressColumn(
                "Success rate", min_value=0, max_value=100, format="%.0f%%"
            ),
            "avg_duration_min": st.column_config.NumberColumn("Avg duration", format="%.1f min"),
            "last_status": "Last status",
            "last_started_at": st.column_config.DatetimeColumn("Last run", format="D MMM, HH:mm"),
            "open_failures": st.column_config.NumberColumn("Open failures"),
        },
    )
