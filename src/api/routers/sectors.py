"""Sector endpoints."""

import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from src.api.deps import get_db, parse_year, q, records

router = APIRouter(tags=["sectors"])


def _universe(db: sqlite3.Connection, fy: int | None):
    where, params = ("r.is_latest = 1", ()) if fy is None else ("r.fy = ?", (fy,))
    return q(
        db,
        f"""SELECT r.*, c.company_name, s.broad_sector, s.sub_sector FROM financial_ratios r JOIN companies c ON c.id = r.company_id
                     JOIN sectors s ON s.company_id = r.company_id WHERE {where}""",
        params,
    )


@router.get("/sectors")
def sectors(db: sqlite3.Connection = Depends(get_db)):
    """Every sector with company count and median ROE / P/E (simulated) / D/E (latest year)."""
    df = _universe(db, None)
    pe = q(
        db,
        "SELECT company_id, pe_ratio FROM market_cap WHERE year = (SELECT MAX(year) FROM market_cap)",
    )
    df = df.merge(pe, on="company_id", how="left")
    g = (
        df.groupby("broad_sector")
        .agg(
            company_count=("company_id", "size"),
            median_roe=("return_on_equity_pct", "median"),
            median_pe=("pe_ratio", "median"),
            median_de=("debt_to_equity", "median"),
        )
        .round(2)
        .reset_index()
        .rename(columns={"broad_sector": "sector_name"})
    )
    return records(g.sort_values("sector_name"))


@router.get("/sectors/{sector}/companies")
def sector_companies(
    sector: str, year: str | None = None, db: sqlite3.Connection = Depends(get_db)
):
    """Companies in a sector with their top 8 KPIs (default latest year)."""
    df = _universe(db, parse_year(year))
    match = {s.lower(): s for s in df["broad_sector"].unique()}
    if sector.lower() not in match:
        known = {
            s.lower(): s
            for s in q(db, "SELECT DISTINCT broad_sector FROM sectors")["broad_sector"]
        }
        if sector.lower() in known:
            return []
        raise HTTPException(
            status_code=404,
            detail=f"Sector '{sector}' not found. Valid: {sorted(known.values())}",
        )
    cols = [
        "company_id",
        "company_name",
        "return_on_equity_pct",
        "roce_pct",
        "net_profit_margin_pct",
        "debt_to_equity",
        "revenue_cagr_5y",
        "pat_cagr_5y",
        "free_cash_flow_cr",
        "composite_quality_score",
    ]
    out = df[df["broad_sector"] == match[sector.lower()]][cols].sort_values(
        "composite_quality_score", ascending=False, na_position="last"
    )
    return records(out.round(2))
