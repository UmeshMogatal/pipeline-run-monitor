# Pipeline Run Monitor

A small Streamlit app for demonstrating how to test Streamlit in Snowflake apps. It shows
runs of five fictional data pipeline jobs and lets you acknowledge failures, queue reruns
and download runs as CSV. All data is made up.

The full guide is in [docs/streamlit-testing-guide.html](docs/streamlit-testing-guide.html).
A 30-minute talk with slides and speaker notes is in
[docs/streamlit-testing-talk.html](docs/streamlit-testing-talk.html) (open it in a browser, press P to present).
New to the project? Read [docs/GETTING_STARTED.md](docs/GETTING_STARTED.md) for the status
and setup steps.

## Run it locally

```sh
uv sync
cd app
uv run streamlit run streamlit_app.py
```

Running from `app/` picks up the theme in `app/.streamlit/config.toml`. Locally the app
uses the in-memory backend and seed data in `app/data/runs.csv`; nothing touches Snowflake.

## Run the tests

```sh
uv run pytest tests/unit           # pure Python rules and services
uv run pytest tests/apptest        # Streamlit AppTest, no browser
uv run playwright install chromium # once per machine
uv run pytest tests/e2e            # Playwright, real browser; add --headed to watch
uv run pytest                      # everything (the Snowflake smoke tests skip)
uv run pytest tests/unit tests/apptest --cov   # coverage report with missing lines
```

An opt-in smoke test checks the sandbox's tables, grants and repository round trip. It needs
credentials in `app/.streamlit/secrets.toml` (the guide's "Snowflake smoke test" section
explains how to get them) and never runs in CI:

```sh
RUN_SNOWFLAKE_TESTS=1 uv run --extra snowflake pytest tests/integration   # PowerShell: $env:RUN_SNOWFLAKE_TESTS=1
```

Coverage measures `app/` for the unit and AppTest layers. Playwright starts Streamlit in a
separate process, so it is not counted. Use the report to find untested code, not as a score.
It also writes a browsable HTML report: open `htmlcov/index.html`.

## Layout

```
app/                     everything uploaded to Snowflake
  streamlit_app.py       entry point and navigation
  environment.yml        packages Snowflake installs (warehouse runtime)
  .streamlit/config.toml theme
  views/                 one file per page
  pipeline_monitor/
    domain/              models and rules (pure Python)
    services/            actions: acknowledge, rerun
    repositories/        storage: memory (local, tests) and Snowflake
    ui/                  Streamlit helpers shared by pages
  data/runs.csv          seed data for the memory backend
scripts/generate_seed.py regenerates runs.csv and deploy/sql/02_seed.sql
deploy/sql/              sandbox setup, seed and deploy scripts
tests/                   unit/, apptest/, e2e/
docs/streamlit-testing-guide.html  testing guide
docs/streamlit-testing-talk.html   slides and speaker notes for a 30-minute talk
```

Versions in `pyproject.toml` match `app/environment.yml`, so local runs use the same
Streamlit as Snowflake.
