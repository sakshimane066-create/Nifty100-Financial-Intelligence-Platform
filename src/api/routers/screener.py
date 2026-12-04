"""GET /api/v1/screener - same engine as Module 3 (screener_config.yaml + composite score)."""

import sqlite3
import threading

from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.deps import db_path, get_db, q, records
from src.screener.engine import (
    apply_filters,
    composite_score,
    load_config,
    load_universe,
)

router = APIRouter(tags=["screener"])
_cache: dict = {"key": None, "df": None, "cfg": None}
_lock = threading.Lock()


def universe(db: sqlite3.Connection):
    """Universe + composite score, computed once per database version (file mtime) and reused across requests."""
    key = db_path().stat().st_mtime_ns
    with _lock:
        if _cache["key"] != key:
            cfg = load_config()
            df = load_universe(db)
            df["composite_score"] = composite_score(df, cfg)
            _cache.update(key=key, df=df, cfg=cfg)
        return _cache["df"].copy(), _cache["cfg"]


COLS = [
    "company_id",
    "company_name",
    "broad_sector",
    "composite_score",
    "return_on_equity_pct",
    "roce_pct",
    "debt_to_equity",
    "free_cash_flow_cr",
    "revenue_cagr_5y",
    "pat_cagr_5y",
    "pe_ratio",
]


@router.get("/screener")
def screener(
    min_roe: float | None = None,
    max_de: float | None = Query(None, ge=0),
    min_fcf: float | None = None,
    sector: str | None = None,
    min_rev_cagr_5yr: float | None = None,
    min_cagr: float | None = Query(None, description="alias of min_rev_cagr_5yr"),
    min_pat_cagr_5yr: float | None = None,
    max_pe: float | None = Query(None, gt=0),
    limit: int = Query(100, ge=1, le=500),
    db: sqlite3.Connection = Depends(get_db),
):
    """Screen the universe; results ranked by composite score. P/E is from the SIMULATED market dataset. Invalid parameters return 400."""
    sectors = set(q(db, "SELECT DISTINCT broad_sector FROM sectors")["broad_sector"])
    if sector and sector not in sectors:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown sector '{sector}'. Valid: {sorted(sectors)}",
        )
    df, cfg = universe(db)
    wanted = {
        "min_roe": min_roe,
        "max_de": max_de,
        "min_fcf": min_fcf,
        "min_rev_cagr_5y": (
            min_rev_cagr_5yr if min_rev_cagr_5yr is not None else min_cagr
        ),
        "min_pat_cagr_5y": min_pat_cagr_5yr,
        "max_pe": max_pe,
    }
    active = {k: v for k, v in wanted.items() if v is not None}
    if sector:
        df = df[df["broad_sector"] == sector]
    res = (
        apply_filters(df, active, cfg)
        .sort_values("composite_score", ascending=False)
        .head(limit)
    )
    return records(
        res[COLS]
        .rename(
            columns={
                "company_id": "ticker",
                "company_name": "name",
                "broad_sector": "sector",
            }
        )
        .round(2)
    )
