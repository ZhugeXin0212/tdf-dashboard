"""
Database backend for the Tour de France dashboard.

Two interchangeable backends, selected automatically:

1. **DuckDB over bundled CSVs (default, zero-config, permanent).**
   The race data is static (the 2023 Tour de France is long over), so
   the app ships the full relational dataset as CSV files under
   `data-archive/table/`. DuckDB queries those CSVs directly with real
   SQL -- joins, window functions, everything the Postgres backend
   supports -- with no server, no credentials and no expiry. This is
   ALWAYS the backend used on Streamlit Community Cloud unless the
   deployer explicitly opts into Postgres (see below).

2. **Supabase Postgres (opt-in only).** Postgres is never selected
   automatically, even if a DATABASE_URL secret is present. Streamlit
   Cloud keeps app secrets across redeploys, so a stale coursework
   DATABASE_URL would otherwise silently override the CSV backend and
   crash the app when that database becomes unreachable. To use
   Postgres deliberately, set the environment variable
   `TDF_USE_POSTGRES=1` AND provide DATABASE_URL via secrets/env.

Both paths expose the same `run_query(sql, params)` contract used by
`analytics.py` and the views, so switching backends requires no
changes anywhere else in the codebase.
"""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import streamlit as st

TABLE_DIR = Path(__file__).parent / "data-archive" / "table"


def _use_postgres() -> bool:
    """Postgres is opt-in only; a stale DATABASE_URL must never hijack the app."""
    return os.environ.get("TDF_USE_POSTGRES", "").strip().lower() in {
        "1", "true", "yes", "on"
    }


def _database_url() -> str | None:
    # Ignore DATABASE_URL entirely unless Postgres was explicitly enabled.
    # This is the fix for the Streamlit Cloud OperationalError: an old
    # coursework secret was still set, so run_query() kept trying Postgres.
    if not _use_postgres():
        return None
    try:
        if "DATABASE_URL" in st.secrets:
            return st.secrets["DATABASE_URL"]
    except Exception:
        # st.secrets raises if no secrets.toml exists at all -- that's
        # fine, we just fall back to the environment variable below.
        pass
    return os.environ.get("DATABASE_URL")


@st.cache_resource(show_spinner=False)
def _get_duckdb():
    """One DuckDB connection for the app's lifetime; CSVs registered as views."""
    import duckdb

    con = duckdb.connect()  # in-memory: CSVs are read directly as tables
    for csv in sorted(TABLE_DIR.glob("*.csv")):
        # Table name = CSV stem; exit.csv -> exit_record (the Postgres
        # table name, because EXIT is a reserved word in SQL).
        name = "exit_record" if csv.stem == "exit" else csv.stem
        # CREATE VIEW cannot take bound parameters in DuckDB ("Unexpected
        # prepared parameter"), so interpolate the path as a SQL literal.
        # The path comes from our own repo glob, never from user input.
        path = str(csv).replace("'", "''")
        con.execute(
            "create view "
            + name
            + " as select * from read_csv('"
            + path
            + "', header = true)"
        )
    return con


def _inline_params(sql: str, params: dict) -> str:
    """Substitute SQLAlchemy-style %(name)s placeholders with quoted literals.

    Safe in this app: every parameter is a UI-selected value from a
    fixed option list built from the same dataset (team / rider names),
    never free-form user input.
    """
    for key, value in params.items():
        safe = str(value).replace("'", "''")
        sql = sql.replace(f"%({key})s", "'" + safe + "'")
    return sql


@st.cache_resource(show_spinner=False)
def _get_postgres_engine():
    from sqlalchemy import create_engine

    db_url = _database_url()
    if not db_url:
        st.error(
            "Postgres was explicitly enabled (TDF_USE_POSTGRES=1) but no "
            "DATABASE_URL was found.\n\n"
            "Add DATABASE_URL under Streamlit secrets or as an environment "
            "variable, or unset TDF_USE_POSTGRES to use the bundled CSV "
            "backend (the default)."
        )
        st.stop()
    return create_engine(db_url, pool_pre_ping=True)


@st.cache_data(ttl=600, show_spinner=False)
def run_query(sql: str, params: dict | None = None) -> pd.DataFrame:
    """Run a read-only SQL query and return a DataFrame.

    Routes to DuckDB-over-CSV by default. Postgres is used only when
    TDF_USE_POSTGRES is explicitly set to a truthy value AND a
    DATABASE_URL is configured. Results are cached for 10 minutes; the
    underlying race data is static, so a short cache is safe and keeps
    the dashboard responsive when users change filters that map to the
    same underlying query.
    """
    if _database_url():
        engine = _get_postgres_engine()
        with engine.connect() as conn:
            return pd.read_sql(sql, conn, params=params)

    con = _get_duckdb()
    if params:
        sql = _inline_params(sql, params)
    return con.execute(sql).df()
