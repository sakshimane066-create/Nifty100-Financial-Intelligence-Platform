"""Shared API helpers: DB connection per request, JSON cleaning, ticker / year validation."""

from __future__ import annotations

import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Iterator

import pandas as pd
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[2]


def db_path() -> Path:
    """Database path from DB_PATH (relative paths are resolved against the project root)."""
    p = Path(os.getenv("DB_PATH", ROOT / "data" / "nifty100.db"))
    return p if p.is_absolute() else ROOT / p


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: one short-lived read connection per request; 503 when the database is unavailable."""
    path = db_path()
    if not path.exists():
        raise HTTPException(
            status_code=503,
            detail=f"Database unavailable at {path.name}; run `python -m src.pipeline`",
        )
    # one connection per request, so crossing FastAPI worker threads is safe (the dependency and the endpoint can run on different threads)
    conn = sqlite3.connect(path, check_same_thread=False)
    try:
        yield conn
    finally:
        conn.close()


def q(db: sqlite3.Connection, sql: str, params: tuple = ()) -> pd.DataFrame:
    """Parameterised SELECT -> DataFrame (never string-format user input into SQL)."""
    try:
        return pd.read_sql_query(sql, db, params=params)
    except (pd.errors.DatabaseError, sqlite3.OperationalError) as exc:
        raise HTTPException(
            status_code=503, detail=f"Database not ready: {exc}"
        ) from exc


def records(df: pd.DataFrame) -> list[dict]:
    """DataFrame -> JSON-safe list of dicts (NaN / inf -> null, numpy -> python)."""
    return json.loads(
        df.replace([float("inf"), float("-inf")], None).to_json(orient="records")
    )


def norm_ticker(t: str) -> str:
    """Upper-case and strip, like the ETL does."""
    return t.strip().upper()


def require_company(db: sqlite3.Connection, ticker: str) -> str:
    """Return the normalised ticker or raise 404."""
    t = norm_ticker(ticker)
    if q(db, "SELECT 1 FROM companies WHERE id = ?", (t,)).empty:
        raise HTTPException(status_code=404, detail=f"Ticker '{t}' not found")
    return t


_YEAR = re.compile(r"^(\d{4})(?:-\d{2})?$")


def parse_year(value: str | None, name: str = "year") -> int | None:
    """'2023' or '2023-03' -> 2023 (fiscal year). None passes through; anything else is a 400."""
    if value is None or value == "":
        return None
    m = _YEAR.match(value.strip())
    if not m:
        raise HTTPException(
            status_code=400, detail=f"{name} must be YYYY or YYYY-MM, got '{value}'"
        )
    return int(m.group(1))


def year_range(from_year: str | None, to_year: str | None) -> tuple[int, int]:
    """Validated (from, to) fiscal-year bounds; open ends become wide defaults."""
    lo, hi = parse_year(from_year, "from_year"), parse_year(to_year, "to_year")
    lo, hi = lo if lo is not None else 0, hi if hi is not None else 9999
    if lo > hi:
        raise HTTPException(
            status_code=400, detail="from_year must not be after to_year"
        )
    return lo, hi
