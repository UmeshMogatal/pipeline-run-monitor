# CLAUDE.md

Orientation for engineers and AI assistants working in this repo. Keep it current when
the layout, commands or conventions change.

## What this is

Pipeline Run Monitor is a sample Streamlit in Snowflake app. Its job is to show how to
test such apps with unit tests, Streamlit AppTest and Playwright. It shows runs of five
fictional pipeline jobs and lets a user acknowledge failures, queue reruns and download
runs as CSV.

- All data is invented. Never add client data, client names or client branding.
- The audience is data engineers in general, so keep docs free of any one client's
  environment (proxies, certificates, account names other than the sandbox below).
- The testing guide is `docs/streamlit-testing-guide.html`; `README.md` has the short version.
  `docs/streamlit-testing-talk.html` is a 30-minute talk built on the demo pull requests #1 to #4.
  If a demo or a test it quotes changes, update the talk too.

## Runtime and versions

The app runs on the Streamlit in Snowflake **warehouse runtime**. Snowflake installs
packages from `app/environment.yml` (Snowflake Anaconda channel); `pyproject.toml` is
for local work only.

- Pins: Python 3.11, `streamlit==1.52.2`, `pandas==2.2.3`, `altair==5.5.0`. Keep
  `pyproject.toml` and `app/environment.yml` identical, and re-lock with `uv lock`.
- Before bumping, check the version exists on the channel
  (`select * from information_schema.packages where package_name = 'streamlit'`) and
  that the warehouse runtime accepts it.
- Don't use Streamlit APIs newer than the pinned version. Check the installed docs or
  source in `.venv` rather than memory.
- Only built-in fonts. Streamlit in Snowflake blocks external downloads.

## Commands

Run from the repo root unless noted.

```sh
uv sync                              # create .venv from uv.lock
cd app && uv run streamlit run streamlit_app.py   # run locally (from app/ for the theme)
uv run pytest                        # all tests, about 40 s
uv run pytest tests/unit tests/apptest --cov   # coverage of app/ (e2e is not measured); HTML in htmlcov/
uv run pytest tests/unit             # rules and services, under a second
uv run pytest tests/apptest          # AppTest, a few seconds
uv run playwright install chromium   # once per machine
uv run pytest tests/e2e              # Playwright; --headed --slowmo 300 to watch
uv run ruff format . && uv run ruff check .
uv run python scripts/generate_seed.py   # rebuild app/data/runs.csv and deploy/sql/02_seed.sql
```

## Layout

```
app/                        everything uploaded to Snowflake
  streamlit_app.py          entry point: page config, logo, st.navigation
  environment.yml           Snowflake's package list
  .streamlit/config.toml    theme
  assets/logo.svg
  views/                    one file per page (overview.py, runs.py)
  pipeline_monitor/
    config.py               APP_BACKEND, APP_NOW, APP_USER; seed path and seed clock
    bootstrap.py            builds the service for the chosen backend
    domain/                 models.py, rules.py: pure Python, no st, no SQL
    services/run_service.py actions: acknowledge, rerun; raises ActionError
    repositories/           base.py (interface), memory.py, snowflake.py
    ui/                     state.py (service per session, user, flash), components.py, frames.py
  data/runs.csv             seed for the memory backend (generated)
scripts/generate_seed.py
deploy/sql/                 01_setup.sql, 02_seed.sql (generated), 03a_git_integration.sql, 03_deploy.sql
tests/                      unit/, apptest/, e2e/, integration/ (opt-in), conftest.py
docs/streamlit-testing-guide.html  testing guide
docs/streamlit-testing-talk.html   talk: slides, speaker notes, live demos (P to present)
```

## Architecture rules

- Calls go one way: `views` -> `services` -> `domain.rules`, and `services` ->
  `repositories`. Pages hold the Streamlit calls only; rules hold the logic.
- `repositories/` is the only code that touches storage. A new storage need means a new
  method on `base.py` and on both the memory and Snowflake repositories.
- The memory backend lives in `st.session_state` (one copy per browser session), so each
  session and each test starts from the seed. Changes are not saved.
- Actions run in `on_click` callbacks and report back through `ui.state.flash`, so the
  page redraws with the new state.
- Timestamps are naive UTC everywhere. On the Snowflake backend the clock is real UTC
  time; on the memory backend it is `config.SEED_NOW` unless `APP_NOW` is set.
- Pages show times in IST (`config.DISPLAY_OFFSET`, a fixed UTC+5:30). They shift runs with
  `rules.shift_times` before display, so day boundaries follow IST too. Actions still go to
  the service by run id and are stamped in UTC.
- Viewer identity goes through `ui.state.current_user()`: Snowflake `user_name`, then
  `APP_USER`, then email, then `local.developer`.

## Testing conventions

- A feature isn't done until it has tests at each layer that applies: a unit test for
  its rule, an AppTest for its widget behaviour, and a Playwright step only when it needs
  a real browser (download, navigation, rendering).
- Every widget gets a `key=`. AppTest finds widgets by key; Playwright finds them by role
  and label, falling back to the `.st-key-<key>` class.
- Before finishing a feature, run `uv run pytest tests/unit tests/apptest --cov` and check
  that the new code has no unexplained gaps in the Missing column. Don't chase a percentage
  or add `# pragma: no cover` to raise it. Gaps that need Snowflake are expected.
- When a change adds or alters a command, convention or test layer, update
  `docs/streamlit-testing-guide.html` (and `README.md` if it lists the same thing) in the
  same change.
- Tests never touch Snowflake, with one opt-in exception: `tests/integration/` is a smoke
  test of the sandbox objects, grants and repository round trip. It skips unless
  `RUN_SNOWFLAKE_TESTS=1`, so a plain `uv run pytest` never runs it, and it refuses to run
  outside the sandbox. Ask before running it locally. CI runs it in its own job (below). The root `tests/conftest.py` forces `APP_BACKEND=memory`,
  pins `APP_NOW` and sets `APP_USER=test.user` for every test.
- CI (`.github/workflows/ci.yml`) runs on every push to `main` and every pull request:
  lint, unit tests, AppTest and Playwright, as four jobs, so a pull request shows which layer
  failed. Those use no secrets, so keep Snowflake out of them. A failed browser test uploads
  a screenshot and a trace as the `playwright-traces` artifact. A fifth job, Snowflake smoke, runs `tests/integration` on pushes to
  `main` and on manual runs only, using the repository secrets `SNOWFLAKE_ACCOUNT`,
  `SNOWFLAKE_USER` and `SNOWFLAKE_TOKEN`. It skips the deployed-app check until the app is
  deployed.
- Expected numbers in tests come from the seed: 28 days, 276 runs, 28 failed, 5 open;
  66 runs in the last 7 days and 136 in the last 14. If you change the seed generator, rerun it and update those numbers.
- AppTest quirks: it fakes `st.user` with `test@example.com`; selectbox `set_value`
  takes the option value, not the label `format_func` shows; `segmented_control` is
  `at.button_group` and `set_value` takes a list. Clicking another widget on that page
  then fails unless the control was set first (see `click()` in `test_overview_page.py`).
- Playwright: `tests/e2e/conftest.py` starts one `streamlit run` per session on a free
  port and raises the `expect` timeout to 10 s, because the first page can be slow to warm up. Text areas only send their value on Ctrl+Enter or blur, so `enter_note` presses
  Ctrl+Enter before the next click.

## Snowflake

- Only the sandbox: role `FR_POC_STREAMLIT_TESTS`, warehouse `POC_STREAMLIT_TESTS_WH`,
  database `POC_STREAMLIT_TESTS_DB`, schema `PIPELINE_MONITOR`, table `PIPELINE_RUNS`,
  stage `APP_STAGE`, app `PIPELINE_RUN_MONITOR`. Don't connect to any other account.
- Ask before running anything against the sandbox. `01_setup.sql` and `02_seed.sql` have
  been run. `03a_git_integration.sql` needs an account administrator, and
  `03_deploy.sql` has not been run yet.
- The app is deployed from GitHub: `03_deploy.sql` creates a Git repository object,
  fetches it and creates the Streamlit app from `app/` on `main`. Push before deploying.
  Everything under `app/` is picked up, so a new folder needs no script change.
- Local Snowflake credentials live in `app/.streamlit/secrets.toml` (git-ignored). Copy
  `secrets.toml.example` to create it. The `user` value is the login name.
- SQL binds every value with `?` parameters. Never format values into SQL text.

## Style

- Python: ruff, line length 100. This is a teaching repo that is shown on screen, so comment
  generously: each test says what behaviour it protects, and code says why it is built the
  way it is (testing mechanics, Streamlit reruns, layer boundaries). Don't restate a line.
- Design: dark ink `#1F242F`, grey text `#5D6471`, lime accent `#EEFB87`, borders
  `#E5E8EE`. The app gets this from `config.toml` (lime is too light for white button
  text, so primary is the ink colour). Prefer native Streamlit layout and theme over CSS.
- `docs/streamlit-testing-guide.html` uses the same palette: lime banner rule and table headers, ink
  headings, no external resources, works at phone width.
- Writing: sentence case, plain language, no em dashes.
