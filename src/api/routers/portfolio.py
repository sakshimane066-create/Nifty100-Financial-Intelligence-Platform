"""Portfolio-level statistics."""

import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from src.analytics.clustering import portfolio_stats
from src.api.deps import get_db, parse_year, records
from src.api.routers.sectors import _universe

router = APIRouter(tags=["portfolio"])


@router.get("/portfolio/stats")
def portfolio(year: str | None = None, db: sqlite3.Connection = Depends(get_db)):
    """P10 / P25 / P50 / P75 / P90 (plus mean and std) of the 10 core KPIs across the universe."""
    df = _universe(db, parse_year(year))
    if df.empty:
        raise HTTPException(status_code=404, detail="No data for that year")
    return records(portfolio_stats(df).drop(columns=["column"]))
