"""Peer-group endpoints."""

import sqlite3

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException

from src.analytics.peer import PEER_METRICS, RADAR_METRICS, radar_normalised
from src.api.deps import get_db, parse_year, q, require_company

router = APIRouter(tags=["peers"])


def _year(db: sqlite3.Connection, group: str, year: str | None) -> int:
    fy = parse_year(year)
    if fy is not None:
        return fy
    d = q(
        db, "SELECT MAX(fy) AS fy FROM peer_percentiles WHERE peer_group = ?", (group,)
    )
    return int(d["fy"].iloc[0]) if pd.notna(d["fy"].iloc[0]) else 0


def _group(db: sqlite3.Connection, name: str) -> str:
    groups = q(db, "SELECT DISTINCT peer_group_name FROM peer_groups")[
        "peer_group_name"
    ].tolist()
    m = {g.lower(): g for g in groups}
    if name.lower() not in m:
        raise HTTPException(
            status_code=404,
            detail=f"Peer group '{name}' not found. Valid: {sorted(groups)}",
        )
    return m[name.lower()]


@router.get("/peers/{group_name}")
def peer_group(
    group_name: str, year: str | None = None, db: sqlite3.Connection = Depends(get_db)
):
    """Every company in a peer group with its within-group percentile rank (0-1, 1 = best) for 10 metrics."""
    g = _group(db, group_name)
    fy = _year(db, g, year)
    pp = q(
        db,
        "SELECT company_id, metric, value, percentile_rank FROM peer_percentiles WHERE peer_group = ? AND fy = ?",
        (g, fy),
    )
    members = q(
        db,
        "SELECT company_id, is_benchmark FROM peer_groups WHERE peer_group_name = ?",
        (g,),
    )
    out = []
    for r in members.itertuples():
        sub = pp[pp["company_id"] == r.company_id]
        out.append(
            {
                "ticker": r.company_id,
                "is_benchmark": bool(r.is_benchmark),
                "year": fy,
                "percentile_ranks": {
                    PEER_METRICS[m][0]: (None if pd.isna(v) else round(float(v), 3))
                    for m, v in zip(sub["metric"], sub["percentile_rank"])
                },
            }
        )
    return out


@router.get("/companies/{ticker}/peers/compare")
def peer_compare(
    ticker: str,
    year: str | None = None,
    group: str | None = None,
    db: sqlite3.Connection = Depends(get_db),
):
    """Radar data: 8 axes (0-100 within the group, 100 = best) for the company, the group average and the benchmark."""
    t = require_company(db, ticker)
    mine = q(
        db,
        "SELECT peer_group_name, is_benchmark FROM peer_groups WHERE company_id = ?",
        (t,),
    )
    if mine.empty:
        raise HTTPException(status_code=404, detail=f"No peer group assigned to {t}")
    g = _group(db, group) if group else mine["peer_group_name"].iloc[0]
    if g not in set(mine["peer_group_name"]):
        raise HTTPException(status_code=404, detail=f"{t} is not a member of '{g}'")
    fy = _year(db, g, year)
    pp = q(
        db,
        "SELECT company_id, metric, value FROM peer_percentiles WHERE peer_group = ? AND fy = ?",
        (g, fy),
    )
    vals = (
        pp.pivot(index="company_id", columns="metric", values="value")
        .reindex(columns=list(PEER_METRICS))
        .astype(float)
    )
    if t not in vals.index:
        raise HTTPException(status_code=404, detail=f"No peer data for {t} in FY{fy}")
    norm = radar_normalised(vals)
    bench = q(
        db,
        "SELECT company_id FROM peer_groups WHERE peer_group_name = ? AND is_benchmark = 1",
        (g,),
    )
    b = bench["company_id"].iloc[0] if not bench.empty else None
    labels = [PEER_METRICS[m][0] for m in RADAR_METRICS]

    def ser(s):
        return {
            lab: (None if pd.isna(v) else round(float(v), 1))
            for lab, v in zip(labels, s)
        }

    return {
        "ticker": t,
        "peer_group": g,
        "year": fy,
        "axes": labels,
        "company": ser(norm.loc[t]),
        "group_average": ser(norm.mean()),
        "benchmark": {
            "ticker": b,
            "values": ser(norm.loc[b]) if b in norm.index else None,
        },
    }
