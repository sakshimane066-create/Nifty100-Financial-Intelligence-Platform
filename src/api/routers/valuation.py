"""Valuation multiples (SIMULATED market data)."""

import sqlite3

from fastapi import APIRouter, Depends

from src.api.deps import get_db, q, records, require_company, year_range

router = APIRouter(tags=["valuation"])


@router.get("/market-cap/{ticker}")
def market_cap(
    ticker: str,
    from_year: str | None = None,
    to_year: str | None = None,
    db: sqlite3.Connection = Depends(get_db),
):
    """Valuation multiples by calendar year (2019-2024). All values come from a SIMULATED dataset."""
    t = require_company(db, ticker)
    lo, hi = year_range(from_year, to_year)
    df = q(
        db,
        """SELECT year, market_cap_crore, pe_ratio, pb_ratio, ev_ebitda, dividend_yield_pct AS div_yield FROM market_cap
                  WHERE company_id = ? AND year BETWEEN ? AND ? ORDER BY year""",
        (t, lo, hi),
    )
    df["is_simulated"] = True
    return records(df)
