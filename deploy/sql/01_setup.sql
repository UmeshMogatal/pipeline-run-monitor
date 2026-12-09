-- One-time setup in the Snowflake sandbox. Run as the sandbox role.
-- Not yet run: review the names with the sandbox owner first.
use role FR_POC_STREAMLIT_TESTS;
use warehouse POC_STREAMLIT_TESTS_WH;
use database POC_STREAMLIT_TESTS_DB;

create schema if not exists PIPELINE_MONITOR;
use schema PIPELINE_MONITOR;

create table if not exists PIPELINE_RUNS (
    run_id          varchar not null primary key,
    job_name        varchar not null,
    started_at      timestamp_ntz not null,
    finished_at     timestamp_ntz,
    status          varchar not null,   -- queued | running | succeeded | failed
    rows_loaded     number,
    error_message   varchar,
    triggered_by    varchar not null,   -- 'schedule', or the user who asked for a rerun
    rerun_of        varchar,
    acknowledged_by varchar,
    acknowledged_at timestamp_ntz,
    ack_note        varchar(500)
);

-- Holds the app's files. Streamlit in Snowflake reads them from here.
create stage if not exists APP_STAGE
    directory = (enable = true)
    comment = 'Pipeline Run Monitor sample app files';
