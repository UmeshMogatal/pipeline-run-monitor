# Working on Pipeline Run Monitor

Start here if you are joining the project. This file says what the project is, where it
stands, and how to get set up. It holds no secrets: ask a teammate for the account
details and create your own token.

## Purpose

A sample Streamlit in Snowflake app that shows how to test such apps with unit tests,
Streamlit AppTest and Playwright. It shows runs of five fictional pipeline jobs and lets
a user acknowledge failures, queue reruns and download runs as CSV. All data is invented.

- Repo: https://github.com/UmeshMogatal/pipeline-run-monitor (public, branch `main`)
- Testing guide: [docs/streamlit-testing-guide.html](streamlit-testing-guide.html). Short version: [README.md](../README.md).
- Conventions and architecture rules: [CLAUDE.md](../CLAUDE.md)

## Status

Done:

- App, tests (68 unit, 19 AppTest and 10 Playwright tests pass) and testing guide.
- Code is on GitHub.
- Snowflake sandbox set up and seeded: schema `PIPELINE_MONITOR`, table `PIPELINE_RUNS`
  (276 rows over 28 days), stage `APP_STAGE`. Verified a local connection with a token works.
- Deploy scripts rewritten to deploy from GitHub (`03a_git_integration.sql`,
  `03_deploy.sql`). Package pins checked against the Snowflake channel.

Not done:

- Create `GITHUB_API_INTEGRATION`. Needs an account administrator. Run
  `deploy/sql/03a_git_integration.sql`. Update this line when it is done.
- Run `deploy/sql/03_deploy.sql` and check the app in Snowsight.
- Run the Playwright tests after the last changes.

## Local setup

1. Install [uv](https://docs.astral.sh/uv/). On Windows: `winget install --id astral-sh.uv -e`.
2. Clone and install:
   ```sh
   git clone https://github.com/UmeshMogatal/pipeline-run-monitor.git
   cd pipeline-run-monitor
   uv sync
   ```
3. Run the app with the in-memory backend (no Snowflake needed):
   ```sh
   cd app
   uv run streamlit run streamlit_app.py
   ```
4. Run the tests: `uv run pytest tests/unit tests/apptest`. For the browser tests, run
   `uv run playwright install chromium` once, then `uv run pytest tests/e2e`.
5. Before committing: `uv run ruff format . && uv run ruff check .`

## Connect to Snowflake

Only the sandbox: role `FR_POC_STREAMLIT_TESTS`, warehouse `POC_STREAMLIT_TESTS_WH`,
database `POC_STREAMLIT_TESTS_DB`, schema `PIPELINE_MONITOR`. Don't use any other account.

1. Get the account identifier and your login name from a teammate, or from Snowsight
   under your profile, then Account details.
2. Create a programmatic access token (PAT) for your own user in Snowsight, under your
   user settings, then Authentication. Choose the sandbox role and copy the token
   when it is shown. It is only shown once.
3. Copy the template and fill it in:
   ```sh
   cp app/.streamlit/secrets.toml.example app/.streamlit/secrets.toml
   ```
   - `account`: the account identifier, such as `ORG-ACCOUNT`.
   - `user`: your **login name** (often an email address), not your user name. A wrong
     value gives "Programmatic access token is invalid".
   - `token`: your PAT.
4. Run against Snowflake from `app/`:
   ```sh
   APP_BACKEND=snowflake uv run --extra snowflake streamlit run streamlit_app.py
   ```
   Acknowledging or queuing a rerun there writes to the sandbox table.

`app/.streamlit/secrets.toml` is git-ignored. Never commit a token, paste it into chat or
put it in a file that is tracked. If one leaks, revoke it in Snowsight and create a new one.

## Deploy to Snowflake

The app is deployed from GitHub, so push to `main` first.

1. One time, an account administrator runs `deploy/sql/03a_git_integration.sql`.
2. Run `deploy/sql/03_deploy.sql` as the sandbox role, in a worksheet or with
   `snow sql -f deploy/sql/03_deploy.sql`. It fetches the repo and creates the app from
   `app/` on `main`. Run it again after each push to update the app.
3. Open the app in Snowsight under Projects, then Streamlit.

Setup and seed scripts (`01_setup.sql`, `02_seed.sql`) have already been run. Re-run
`02_seed.sql` to refresh the data; it empties the table first.

## Working together

- Branch off `main`, open a pull request and ask the other person to review it.
- Ask before running anything against the sandbox, and say in the chat when you do.
- A feature is not done until it has tests at each layer that applies (see CLAUDE.md).
- Keep this file current when the status or the setup steps change.
