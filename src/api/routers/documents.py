"""Annual-report links for a company."""

import sqlite3

from fastapi import APIRouter, Depends

from src.api.deps import get_db, q, records, require_company, year_range

router = APIRouter(prefix="/companies", tags=["documents"])


@router.get("/{ticker}/documents")
def documents(
    ticker: str,
    from_year: str | None = None,
    to_year: str | None = None,
    db: sqlite3.Connection = Depends(get_db),
):
    """Annual-report links. `is_url_valid` means the URL is well-formed (http/https); link liveness is not checked by the API."""
    t = require_company(db, ticker)
    lo, hi = year_range(from_year, to_year)
    df = q(
        db,
        "SELECT year, annual_report FROM documents WHERE company_id = ? AND year BETWEEN ? AND ? ORDER BY year DESC",
        (t, lo, hi),
    )
    df["is_url_valid"] = (
        df["annual_report"].fillna("").str.startswith(("http://", "https://"))
    )
    return records(df)
