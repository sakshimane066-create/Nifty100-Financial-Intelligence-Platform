"""Company endpoints: list, profile, P&L, balance sheet, cash flow, ratios."""

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.deps import get_db, parse_year, q, records, require_company, year_range

router = APIRouter(prefix="/companies", tags=["companies"])
LATEST = "r.is_latest = 1"


@router.get("")
def list_companies(
    sector: str | None = None,
    market_cap_category: str | None = None,
    search: str | None = Query(None, max_length=60),
    db: sqlite3.Connection = Depends(get_db),
):
    """All companies with id, name, sector, sub-sector and latest ROE / ROCE. Filters: sector, market_cap_category, search (name or ticker)."""
    sectors = set(q(db, "SELECT DISTINCT broad_sector FROM sectors")["broad_sector"])
    cats = set(
        q(db, "SELECT DISTINCT market_cap_category FROM sectors")["market_cap_category"]
    )
    if sector and sector not in sectors:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown sector '{sector}'. Valid: {sorted(sectors)}",
        )
    if market_cap_category and market_cap_category not in cats:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown market_cap_category '{market_cap_category}'. Valid: {sorted(cats)}",
        )
    df = q(
        db,
        f"""SELECT c.id, c.company_name, s.broad_sector, s.sub_sector, s.market_cap_category, r.return_on_equity_pct AS roe_pct, r.roce_pct
                   FROM companies c LEFT JOIN sectors s ON s.company_id = c.id
                   LEFT JOIN financial_ratios r ON r.company_id = c.id AND {LATEST} ORDER BY c.id""",
    )
    if sector:
        df = df[df["broad_sector"] == sector]
    if market_cap_category:
        df = df[df["market_cap_category"] == market_cap_category]
    if search:
        s = search.strip().lower()
        df = df[
            df["id"].str.lower().str.contains(s, regex=False)
            | df["company_name"].str.lower().str.contains(s, regex=False)
        ]
    return records(df)


@router.get("/{ticker}")
def company_profile(
    ticker: str, year: str | None = None, db: sqlite3.Connection = Depends(get_db)
):
    """Full company profile: master data, sector, KPIs for the year (default latest), pros / cons and peer groups."""
    t = require_company(db, ticker)
    fy = parse_year(year)
    co = q(
        db,
        """SELECT c.id, c.company_name, c.about_company, c.website, c.nse_profile, c.bse_profile, c.face_value, c.book_value,
                         s.broad_sector, s.sub_sector, s.market_cap_category FROM companies c LEFT JOIN sectors s ON s.company_id = c.id WHERE c.id = ?""",
        (t,),
    )
    kp = (
        q(
            db,
            "SELECT * FROM financial_ratios WHERE company_id = ? AND is_latest = 1",
            (t,),
        )
        if fy is None
        else q(
            db,
            "SELECT * FROM financial_ratios WHERE company_id = ? AND fy = ?",
            (t, fy),
        )
    )
    if kp.empty:
        raise HTTPException(status_code=404, detail=f"No KPI data for {t} in FY{fy}")
    pc = q(
        db,
        "SELECT type, text, confidence_pct FROM pros_cons_generated WHERE company_id = ? ORDER BY confidence_pct DESC",
        (t,),
    )
    groups = q(
        db, "SELECT peer_group_name FROM peer_groups WHERE company_id = ?", (t,)
    )["peer_group_name"].tolist()
    out = records(co)[0]
    out.update(
        kpis=records(kp)[0],
        pros=[r for r in records(pc) if r["type"] == "pro"],
        cons=[r for r in records(pc) if r["type"] == "con"],
        peer_groups=groups,
    )
    return out


def _series(
    db,
    table: str,
    ticker: str,
    from_year: str | None,
    to_year: str | None,
    drop: tuple[str, ...] = ("id",),
):
    t = require_company(db, ticker)
    lo, hi = year_range(from_year, to_year)
    df = q(
        db,
        f"SELECT * FROM {table} WHERE company_id = ? AND fy BETWEEN ? AND ? ORDER BY fy",
        (t, lo, hi),
    )  # table is a fixed literal, never user input
    return records(df.drop(columns=[c for c in drop if c in df.columns]))


@router.get("/{ticker}/pl")
def profit_and_loss(
    ticker: str,
    from_year: str | None = None,
    to_year: str | None = None,
    db: sqlite3.Connection = Depends(get_db),
):
    """Annual P&L rows (YYYY-MM labels). Optional from_year / to_year (YYYY or YYYY-MM)."""
    return _series(db, "profitandloss", ticker, from_year, to_year)


@router.get("/{ticker}/bs")
def balance_sheet(
    ticker: str,
    from_year: str | None = None,
    to_year: str | None = None,
    db: sqlite3.Connection = Depends(get_db),
):
    """Balance sheet rows. Note: SBIN has none in the source data (empty list)."""
    return _series(db, "balancesheet", ticker, from_year, to_year)


@router.get("/{ticker}/cashflow")
def cash_flow(
    ticker: str,
    from_year: str | None = None,
    to_year: str | None = None,
    db: sqlite3.Connection = Depends(get_db),
):
    """Cash flow rows: CFO, CFI, CFF, net cash flow."""
    return _series(db, "cashflow", ticker, from_year, to_year)


@router.get("/{ticker}/ratios")
def ratios(
    ticker: str, year: str | None = None, db: sqlite3.Connection = Depends(get_db)
):
    """Computed KPIs per year (default all years)."""
    t = require_company(db, ticker)
    fy = parse_year(year)
    df = (
        q(db, "SELECT * FROM financial_ratios WHERE company_id = ? ORDER BY fy", (t,))
        if fy is None
        else q(
            db,
            "SELECT * FROM financial_ratios WHERE company_id = ? AND fy = ?",
            (t, fy),
        )
    )
    return records(df)
