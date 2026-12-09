# Tour de France Dashboard (BT5110 Task 3)

A self-built, cloud-deployable OLAP dashboard for the 2023 Tour de
France dataset, built with Streamlit + Plotly.

**Data backend (zero-config, permanent):** the full relational dataset
ships with the repo as CSV files (`data-archive/table/`), queried
directly with [DuckDB](https://duckdb.org) -- real SQL including joins
and window functions, no server and no credentials, so the deployed
app can never break due to an expired database.

**Postgres is opt-in only.** A `DATABASE_URL` secret left over from the
coursework setup is deliberately ignored unless you also set the
environment variable `TDF_USE_POSTGRES=1`. This prevents a stale secret
from silently overriding the CSV backend and crashing the app with a
SQLAlchemy `OperationalError`.

## Structure (business-dashboard storyline)

Every analysis page follows the same pattern: **business question →
headline findings → evidence (interactive, drillable charts) → "So
what?" implications** for a named stakeholder. All findings are
computed live from the bundled CSVs through DuckDB (`analytics.py`), so
the narrative updates automatically when the data is refreshed.

| Section | Page (`views/`) | Answers | Covers |
|---|---|---|---|
| Executive Summary | `home.py` | Six headline findings + race at a glance | — |
| 1 · Race Outcome | `race_story.py` | Yellow-jersey timeline, GC storyline, margin decomposition by terrain, pivotal stage, bonus counterfactual | 3c · E1 E7 E10 |
| | `stage_drilldown.py` | Stage selectivity, attrition, ITT / longest-day catalogues, stage in focus | 3a · E2 E11 E15 |
| 2 · Performance Drivers | `classification_comparison.py` | Four leaderboards, classification overlap, parallel ranks, Mountain GC proxy, consistency | 3b · E4 E12 |
| | `terrain_pace.py` | Climber vs time-trialist profile map, mountain contours, pace index by terrain | E5 E6 |
| 3 · Stakeholder Views | `team_strategy.py` | Depth vs star power, team burden & contribution, top-10 intensity, leader risk | 3c · E3 E13 E14 |
| | `country_participation.py` | Participation, conversion (riders → results), nation drill-down | 3d · E8 E9 |
| Reference | `all_riders.py`, `all_teams.py` | Directories + rider stage-by-stage profile | — |
| | `requirements_map.py` | Requirement → page map, metric definitions, data caveats | — |

Shared code: `analytics.py` (cached SQL loaders + insight helpers),
`style.py` (theme and storytelling components: `business_question`,
`finding_card`, `kpi_row`, `insight_card`, `so_what`).

**Note on Points / King of the Mountains:** the raw source data has no
intermediate-sprint or climb-category points, so these two
classifications are simplified proxies derived from stage finish rank
and stage type. This is clearly flagged in-app and should be stated
the same way in the written report (see docstring at the top of
`views/classification_comparison.py`).

## Local setup

1. Install dependencies (ideally in a virtualenv):
   ```bash
   pip install -r requirements.txt
   ```

2. (Optional) To use the original Postgres instance instead of the
   bundled CSVs, copy the example secrets, fill in your Supabase
   connection string, and set `TDF_USE_POSTGRES=1`:
   ```bash
   cp .streamlit/secrets.toml.example .streamlit/secrets.toml
   export TDF_USE_POSTGRES=1
   ```
   `.streamlit/secrets.toml` is gitignored -- never commit it. For the
   default CSV backend, skip this step entirely -- no secrets needed.

3. Run the app:
   ```bash
   streamlit run app.py
   ```
   It opens at http://localhost:8501.

## Deploying to Streamlit Community Cloud

1. Push this `Dashboard/` folder (including `requirements.txt`, but
   **not** `.streamlit/secrets.toml`) to a GitHub repo.
2. Go to https://share.streamlit.io, sign in, click "New app", point it
   at the repo and `app.py`.
3. Leave "Settings -> Secrets" **empty**. The app reads the CSVs from
   the repo and needs no credentials. (An old `DATABASE_URL` secret is
   harmless now, but deleting it avoids confusion.)
4. Deploy. Streamlit Cloud will install `requirements.txt` and run
   `app.py` automatically.

**Troubleshooting:** if you see a `sqlalchemy.exc.OperationalError`
after a redeploy, the running container still has the old code or an
explicit `TDF_USE_POSTGRES` env var. In Streamlit Cloud, open
"Manage app -> ⋮ -> Reboot app" (or clear the app cache and redeploy)
so it picks up the latest commit.

## Data refresh

To update the dashboard, replace the CSVs in `data-archive/table/` and
push the commit -- Streamlit Cloud redeploys automatically. No database
reload step is needed. `data-archive/load_to_postgres.py` is kept only
for the optional Postgres path.
