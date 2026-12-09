-- One-time step for an account administrator. The sandbox role cannot run this.
-- Lets Snowflake read the public GitHub repo, and lets the sandbox role use that access.
use role ACCOUNTADMIN;

create api integration if not exists GITHUB_API_INTEGRATION
    api_provider = git_https_api
    api_allowed_prefixes = ('https://github.com/UmeshMogatal')
    enabled = true;

grant usage on integration GITHUB_API_INTEGRATION to role FR_POC_STREAMLIT_TESTS;
