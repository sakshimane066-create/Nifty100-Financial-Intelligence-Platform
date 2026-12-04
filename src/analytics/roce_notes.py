"""Sector-relative ROCE and cross-check vs companies.roce_percentage (plan D13) -> output/sector_roce_notes.csv."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
TOL_PTS = (
    10.0  # engine vs source ROCE gap above which a non-financial company is flagged
)


def roce_notes(df: pd.DataFrame) -> pd.DataFrame:
    """One row per company: engine ROCE, source ROCE, gap, sector median (non-financials) and a flag / note.

    Financials: ROCE is not meaningful, so only the ratio to the financial-sector median is reported for information.
    """
    d = df.copy()
    nonfin = d[d["is_financial"] == 0]
    med_nonfin = nonfin.groupby("broad_sector")["roce_pct"].median()
    med_fin = d.loc[d["is_financial"] == 1, "roce_pct"].median()
    d["sector_median_roce_pct"] = [
        med_fin if f else med_nonfin.get(s)
        for f, s in zip(d["is_financial"], d["broad_sector"])
    ]
    d["roce_vs_sector_ratio"] = d["roce_pct"] / d["sector_median_roce_pct"].where(
        d["sector_median_roce_pct"] > 0
    )
    d["diff_pts"] = d["roce_pct"] - d["roce_source_pct"]
    flags, notes = [], []
    for r in d.itertuples():
        if r.is_financial:
            flags.append("FINANCIAL_NOT_MEANINGFUL")
            notes.append(
                "Bank / NBFC / insurer: ROCE (EBIT / equity + borrowings) is not meaningful; compare ROE and margins; ratio vs financial-sector median shown for information only."
            )
        elif r.bs_scale_suspect:
            flags.append("BS_SCALE_SUSPECT")
            notes.append(
                "Balance sheet on a different scale than the P&L (DQ-17): engine ROCE blank."
            )
        elif pd.isna(r.roce_pct):
            flags.append("NO_ENGINE_VALUE")
            notes.append("No balance sheet / equity in the source data.")
        elif pd.isna(r.roce_source_pct):
            flags.append("NO_SOURCE_VALUE")
            notes.append("companies.xlsx has no roce_percentage.")
        elif abs(r.diff_pts) > TOL_PTS:
            flags.append("DIVERGES_FROM_SOURCE")
            notes.append(
                f"Engine {r.roce_pct:.1f}% vs source {r.roce_source_pct:.1f}%: different definition / period (source is a snapshot; engine uses EBIT = operating profit - depreciation)."
            )
        else:
            flags.append("OK")
            notes.append("")
    d["flag"], d["note"] = flags, notes
    cols = [
        "company_id",
        "broad_sector",
        "is_financial",
        "fy",
        "roce_pct",
        "roce_source_pct",
        "diff_pts",
        "sector_median_roce_pct",
        "roce_vs_sector_ratio",
        "flag",
        "note",
    ]
    return (
        d[cols]
        .rename(columns={"roce_pct": "roce_engine_pct"})
        .round(2)
        .sort_values(["flag", "company_id"])
        .reset_index(drop=True)
    )


def build_roce_notes(
    db_path: Path = ROOT / "data" / "nifty100.db", out_dir: Path = ROOT / "output"
) -> dict:
    """Write sector_roce_notes.csv and return flag counts."""
    with sqlite3.connect(db_path) as c:
        df = pd.read_sql(
            """SELECT r.company_id, r.fy, r.roce_pct, r.is_financial, r.bs_scale_suspect, s.broad_sector, co.roce_percentage AS roce_source_pct
                            FROM financial_ratios r JOIN sectors s ON s.company_id = r.company_id JOIN companies co ON co.id = r.company_id WHERE r.is_latest = 1""",
            c,
        )
    out = roce_notes(df)
    out_dir.mkdir(exist_ok=True)
    out.to_csv(out_dir / "sector_roce_notes.csv", index=False)
    return out["flag"].value_counts().to_dict()


if __name__ == "__main__":
    print(build_roce_notes())
