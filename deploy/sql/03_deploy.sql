-- Upload the app and create the Streamlit object (warehouse runtime).
-- PUT only works from a client such as Snowflake CLI or SnowSQL, not a Snowsight worksheet.
-- Run from the repo root, for example:  snow sql -f deploy/sql/03_deploy.sql
-- Not yet run against the sandbox.
use role FR_POC_STREAMLIT_TESTS;
use warehouse POC_STREAMLIT_TESTS_WH;
use database POC_STREAMLIT_TESTS_DB;
use schema PIPELINE_MONITOR;

put file://app/streamlit_app.py @APP_STAGE/ overwrite = true auto_compress = false;
put file://app/environment.yml @APP_STAGE/ overwrite = true auto_compress = false;
put file://app/.streamlit/config.toml @APP_STAGE/.streamlit/ overwrite = true auto_compress = false;
put file://app/assets/* @APP_STAGE/assets/ overwrite = true auto_compress = false;
put file://app/views/*.py @APP_STAGE/views/ overwrite = true auto_compress = false;
put file://app/pipeline_monitor/*.py @APP_STAGE/pipeline_monitor/ overwrite = true auto_compress = false;
put file://app/pipeline_monitor/domain/*.py @APP_STAGE/pipeline_monitor/domain/ overwrite = true auto_compress = false;
put file://app/pipeline_monitor/services/*.py @APP_STAGE/pipeline_monitor/services/ overwrite = true auto_compress = false;
put file://app/pipeline_monitor/repositories/*.py @APP_STAGE/pipeline_monitor/repositories/ overwrite = true auto_compress = false;
put file://app/pipeline_monitor/ui/*.py @APP_STAGE/pipeline_monitor/ui/ overwrite = true auto_compress = false;

-- No compute pool, so the app runs on the warehouse runtime and installs
-- the packages pinned in environment.yml from the Snowflake Anaconda channel.
create or replace streamlit PIPELINE_RUN_MONITOR
    from '@POC_STREAMLIT_TESTS_DB.PIPELINE_MONITOR.APP_STAGE'
    main_file = 'streamlit_app.py'
    query_warehouse = POC_STREAMLIT_TESTS_WH
    title = 'Pipeline Run Monitor'
    comment = 'Sample app for the Streamlit testing demo. Fictional data.';

-- If Snowsight says the app has no live version, run:
-- alter streamlit PIPELINE_RUN_MONITOR add live version from last;
