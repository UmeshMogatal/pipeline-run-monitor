import streamlit as st

from pipeline_monitor import config
from pipeline_monitor.domain import rules
from pipeline_monitor.domain.models import STATUSES
from pipeline_monitor.services.run_service import ActionError
from pipeline_monitor.ui.components import page_header, status_badge, style_status
from pipeline_monitor.ui.frames import STARTED, runs_frame
from pipeline_monitor.ui.state import (
    current_user,
    flash,
    get_service,
    show_flash,
    take_runs_preset,
)


def _acknowledge(run_id: str) -> None:
    try:
        get_service().acknowledge(run_id, current_user(), st.session_state.get("ack_note", ""))
    except ActionError as e:
        flash("error", str(e))
        return
    flash("success", f"Acknowledged {run_id}.")
    st.session_state["ack_note"] = ""
    st.session_state["selected_run"] = None


def _rerun(run_id: str) -> None:
    try:
        new_run = get_service().rerun(run_id, current_user())
    except ActionError as e:
        flash("error", str(e))
        return
    flash("success", f"Queued {new_run.run_id} as a rerun of {run_id}.")


def _clear_filters() -> None:
    st.session_state["filter_jobs"] = []
    st.session_state["filter_statuses"] = []


page_header("Runs", "Every run, with the failures that still need someone to look at them.")
show_flash()

service = get_service()
# Shown in local time (IST). Actions go to the service by run id and are stamped in UTC.
all_runs = rules.shift_times(service.runs(), config.DISPLAY_OFFSET)
failures = {r.run_id: r for r in rules.open_failures(all_runs)}
job_names = sorted({r.job_name for r in all_runs})

# A drill-down from the Overview sets the filters or picks a failure, before the widgets exist.
if preset := take_runs_preset():
    st.session_state["filter_jobs"] = [j for j in preset["jobs"] if j in job_names]
    st.session_state["filter_statuses"] = [s for s in preset["statuses"] if s in STATUSES]
    if preset["run_id"] in failures:
        st.session_state["selected_run"] = preset["run_id"]

table_col, action_col = st.columns([3, 2])

with table_col.container(border=True):
    with st.container(horizontal=True, vertical_alignment="bottom"):
        jobs = st.multiselect("Job", job_names, placeholder="All jobs", key="filter_jobs")
        statuses = st.multiselect(
            "Status", STATUSES, placeholder="All statuses", key="filter_statuses"
        )
        st.button(
            "Clear filters",
            key="clear_filters",
            icon=":material/filter_alt_off:",
            on_click=_clear_filters,
            disabled=not (jobs or statuses),
        )
    shown = runs_frame(rules.filter_runs(all_runs, jobs, statuses))
    st.dataframe(
        style_status(shown),
        hide_index=True,
        width="stretch",
        height=460,
        column_config={
            "run_id": "Run",
            "job_name": "Job",
            "status": "Status",
            STARTED: st.column_config.DatetimeColumn(
                f"Started ({config.DISPLAY_TZ})", format="D MMM, HH:mm"
            ),
            "duration_min": st.column_config.NumberColumn("Duration", format="%.1f min"),
            "rows_loaded": st.column_config.NumberColumn("Rows", format="localized"),
            "triggered_by": "Triggered by",
            "rerun_of": "Rerun of",
            "error_message": st.column_config.TextColumn("Error", width="large"),
            "acknowledged_by": "Acknowledged by",
            "ack_note": "Note",
        },
    )
    with st.container(horizontal=True, vertical_alignment="center"):
        st.caption(f"{len(shown)} of {len(all_runs)} runs")
        st.space("stretch")
        st.download_button(
            "Download CSV",
            data=shown.to_csv(index=False).encode("utf-8"),
            file_name="pipeline_runs.csv",
            mime="text/csv",
            icon=":material/download:",
            key="download_runs",
            disabled=shown.empty,
        )

with action_col.container(border=True):
    st.markdown(f"**Open failures** :red-badge[{len(failures)}]")
    if not failures:
        st.caption("Nothing needs attention.")
        st.stop()

    selected = st.selectbox(
        "Failed run",
        list(failures),
        index=None,
        format_func=lambda rid: (
            f"{failures[rid].job_name} · {failures[rid].started_at:%d %b %H:%M} · {rid}"
        ),
        placeholder="Choose a failed run",
        key="selected_run",
    )
    if selected is None:
        st.caption("Choose a run to acknowledge it or queue a rerun.")
        st.stop()

    run = failures[selected]
    with st.container(horizontal=True, vertical_alignment="center"):
        status_badge(run.status)
        st.markdown(
            f"**{run.job_name}** · started {run.started_at:%d %b %Y, %H:%M} {config.DISPLAY_TZ}"
        )
    st.code(run.error_message or "No error message recorded.", language=None, wrap_lines=True)

    st.text_area(
        "Note",
        max_chars=rules.MAX_NOTE_LENGTH,
        placeholder="What happened, and does anything need doing?",
        key="ack_note",
    )
    blocker = rules.rerun_blocker(run, all_runs)
    with st.container(horizontal=True):
        st.button(
            "Acknowledge",
            type="primary",
            icon=":material/task_alt:",
            key="ack_button",
            on_click=_acknowledge,
            args=(selected,),
        )
        st.button(
            "Rerun",
            icon=":material/replay:",
            key="rerun_button",
            on_click=_rerun,
            args=(selected,),
            disabled=blocker is not None,
            help=blocker,
        )
    if blocker:
        st.caption(blocker)
