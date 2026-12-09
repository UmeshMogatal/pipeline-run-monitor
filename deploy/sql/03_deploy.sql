-- Create the Streamlit app from the GitHub repo (warehouse runtime).
-- Needs GITHUB_API_INTEGRATION first: see 03a_git_integration.sql.
-- Works in a Snowsight worksheet or with:  snow sql -f deploy/sql/03_deploy.sql
-- To update after a push to main, run this whole file again.
use role FR_POC_STREAMLIT_TESTS;
use warehouse POC_STREAMLIT_TESTS_WH;
use database POC_STREAMLIT_TESTS_DB;
use schema PIPELINE_MONITOR;

-- The repo is public, so no secret is needed.
create git repository if not exists PIPELINE_MONITOR_REPO
    api_integration = GITHUB_API_INTEGRATION
    origin = 'https://github.com/UmeshMogatal/pipeline-run-monitor.git';

-- Pull the latest commits from GitHub.
alter git repository PIPELINE_MONITOR_REPO fetch;

-- No compute pool, so the app runs on the warehouse runtime and installs
-- the packages pinned in environment.yml from the Snowflake Anaconda channel.
-- Only the app/ folder is used, so tests, docs and local secrets are never read.
create or replace streamlit PIPELINE_RUN_MONITOR
    from '@POC_STREAMLIT_TESTS_DB.PIPELINE_MONITOR.PIPELINE_MONITOR_REPO/branches/main/app'
    main_file = 'streamlit_app.py'
    query_warehouse = POC_STREAMLIT_TESTS_WH
    title = 'Pipeline Run Monitor'
    comment = 'Sample app for the Streamlit testing demo. Fictional data.';

-- If Snowsight says the app has no live version, run:
-- alter streamlit PIPELINE_RUN_MONITOR add live version from last;
