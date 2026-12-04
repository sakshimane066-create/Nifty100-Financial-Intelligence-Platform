"""Cash Flow Intelligence (Sprint 5, Days 31-32): CFO quality, CapEx intensity, FCF conversion / CAGR, deleveraging, distress,
capital-allocation distribution and year-over-year pattern changes."""

from __future__ import annotations

import io
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import PatternFill

from src.analytics.cagr import cagr
from src.utils.excel import to_excel_bytes

ROOT = Path(__file__).resolve().parents[2]
NA_FIN = "N/A (Financial)"
REQUIRED = [
    "company_id",
    "sector",
    "cfo_quality_score",
    "cfo_quality_label",
    "capex_intensity_pct",
    "capex_label",
    "fcf_cagr_5yr",
    "fcf_conversion_pct",
    "distress_flag",
    "deleveraging_flag",
    "capital_allocation_label",
]


# ---------------------------------------------------------------- pure classifiers
def cfo_quality_label(score: float | None) -> str:
    """Average yearly CFO / PAT over 5 years: > 1.0 High Quality, 0.5-1.0 Moderate, < 0.5 Accrual Risk."""
    if score is None or pd.isna(score):
        return "Insufficient data"
    return (
        "High Quality"
        if score > 1.0
        else "Moderate" if score >= 0.5 else "Accrual Risk"
    )


def capex_label(pct: float | None) -> str:
    """|investing cash flow| / sales %: < 3 Asset Light, 3-8 Moderate, > 8 Capital Intensive."""
    if pct is None or pd.isna(pct):
        return "Insufficient data"
    return "Asset Light" if pct < 3 else "Moderate" if pct <= 8 else "Capital Intensive"


def fcf_tier(conv_pct: float | None) -> str:
    """FCF / EBITDA %: > 60 Efficient, < 30 CapEx Heavy, else Moderate."""
    if conv_pct is None or pd.isna(conv_pct):
        return "Insufficient data"
    return (
        "Efficient" if conv_pct > 60 else "CapEx Heavy" if conv_pct < 30 else "Moderate"
    )


def is_deleveraging(cff: float, debt_now: float, debt_prev: float) -> bool:
    """Financing outflow (CFF < 0) while borrowings fell year-on-year."""
    return bool(
        pd.notna(cff)
        and pd.notna(debt_now)
        and pd.notna(debt_prev)
        and cff < 0
        and debt_now < debt_prev
    )


def is_distress(cfo: float, cff: float) -> bool:
    """Operating cash outflow (CFO < 0) funded by financing inflow (CFF > 0)."""
    return bool(pd.notna(cfo) and pd.notna(cff) and cfo < 0 and cff > 0)


def avg_cfo_to_pat(
    cfo: pd.Series, pat: pd.Series, years: int = 5, min_valid: int = 3
) -> float:
    """Mean of the yearly CFO / PAT ratios over the last `years` years (years with PAT <= 0 are skipped; each ratio is capped to [-3, 6])."""
    r = (
        (cfo.tail(years) / pat.tail(years).where(pat.tail(years) > 0))
        .dropna()
        .clip(-3, 6)
    )
    return float(r.mean()) if len(r) >= min_valid else np.nan


# ---------------------------------------------------------------- engine
def _load(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql(
        """SELECT r.company_id, r.fy, r.year, r.is_financial, r.sales_cr, r.operating_profit_cr, r.net_profit_cr,
                  r.cash_from_operations_cr AS cfo, r.free_cash_flow_cr AS fcf, r.capex_cr, r.capex_intensity_pct,
                  r.total_debt_cr, r.capital_allocation, c.investing_activity AS cfi, c.financing_activity AS cff
           FROM financial_ratios r LEFT JOIN cashflow c ON c.company_id = r.company_id AND c.year = r.year
           ORDER BY r.company_id, r.fy""",
        conn,
    )


def _fcf_cagr(g: pd.DataFrame, n: int) -> tuple[float | None, str]:
    s = g.set_index("fy")["fcf"]
    last = g["fy"].max()
    if (last - n) not in s.index:
        return None, "INSUFFICIENT"
    return cagr(s[last - n], s[last], n)


def build_intelligence(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (one row per company, distress rows for the last 3 years)."""
    rows, alerts = [], []
    for cid, g in df.groupby("company_id"):
        g = g.sort_values("fy").reset_index(drop=True)
        g["debt_prev"] = g["total_debt_cr"].shift(1)
        g["delev"] = [
            is_deleveraging(a, b, c)
            for a, b, c in zip(g["cff"], g["total_debt_cr"], g["debt_prev"])
        ]
        g["distress"] = [is_distress(a, b) for a, b in zip(g["cfo"], g["cff"])]
        last, fin = g.iloc[-1], bool(g.iloc[-1]["is_financial"])
        t5 = g.tail(5)
        score = np.nan if fin else avg_cfo_to_pat(g["cfo"], g["net_profit_cr"])
        ebitda5 = t5["operating_profit_cr"].sum()
        conv5 = (
            t5["fcf"].sum() / ebitda5 * 100
            if t5["fcf"].notna().sum() >= 4 and ebitda5 > 0
            else np.nan
        )
        conv = (
            last["fcf"] / last["operating_profit_cr"] * 100
            if pd.notna(last["fcf"]) and last["operating_profit_cr"] > 0
            else np.nan
        )
        capex = (
            np.nan
            if pd.isna(last["capex_intensity_pct"])
            else last["capex_intensity_pct"]
        )
        capex5 = (
            (t5["capex_cr"].sum() / t5["sales_cr"].sum() * 100)
            if t5["capex_cr"].notna().sum() >= 4 and t5["sales_cr"].sum() > 0
            else np.nan
        )
        f5, f10 = _fcf_cagr(g, 5), _fcf_cagr(g, 10)

        def rd(v, n=2):
            return None if v is None or pd.isna(v) else round(float(v), n)

        rows.append(
            dict(
                company_id=cid,
                fy=int(last["fy"]),
                is_financial=int(fin),
                cfo_quality_score=rd(score),
                cfo_quality_label=NA_FIN if fin else cfo_quality_label(score),
                capex_intensity_pct=None if fin else rd(capex),
                capex_label=NA_FIN if fin else capex_label(capex),
                fcf_cagr_5yr=rd(f5[0]),
                fcf_conversion_pct=None if fin else rd(conv, 1),
                distress_flag=0 if fin else int(bool(last["distress"])),
                deleveraging_flag=int(bool(last["delev"])),
                capital_allocation_label=last["capital_allocation"],
                capex_intensity_5y_pct=None if fin else rd(capex5),
                fcf_conversion_5y_pct=None if fin else rd(conv5, 1),
                fcf_conversion_tier=NA_FIN if fin else fcf_tier(conv5),
                fcf_cagr_5yr_flag=f5[1],
                fcf_cagr_10yr=rd(f10[0]),
                fcf_cagr_10yr_flag=f10[1],
                deleveraging_years_5y=int(g["delev"].tail(5).sum()),
                distress_years_3y=0 if fin else int(g["distress"].tail(3).sum()),
                fcf_latest_cr=last["fcf"],
                cfo_latest_cr=last["cfo"],
            )
        )
        if not fin:
            for _, y in g.tail(3).iterrows():
                if y["distress"]:
                    alerts.append(
                        dict(
                            company_id=cid,
                            fy=int(y["fy"]),
                            cfo_cr=y["cfo"],
                            cfi_cr=y["cfi"],
                            cff_cr=y["cff"],
                            borrowings_cr=y["total_debt_cr"],
                            borrowings_change_cr=(
                                None
                                if pd.isna(y["debt_prev"])
                                or pd.isna(y["total_debt_cr"])
                                else y["total_debt_cr"] - y["debt_prev"]
                            ),
                            net_profit_cr=y["net_profit_cr"],
                            is_latest_year=int(y["fy"] == last["fy"]),
                            reason="CFO < 0 and CFF > 0: operations funded by financing",
                        )
                    )
    return pd.DataFrame(rows), pd.DataFrame(
        alerts,
        columns=[
            "company_id",
            "fy",
            "cfo_cr",
            "cfi_cr",
            "cff_cr",
            "borrowings_cr",
            "borrowings_change_cr",
            "net_profit_cr",
            "is_latest_year",
            "reason",
        ],
    )


def sign_label(cfo: int, cfi: int, cff: int) -> str:
    """'(+,-,-)' style label for a cash-flow sign triple."""
    return "(" + ",".join("+" if x >= 0 else "-" for x in (cfo, cfi, cff)) + ")"


def capital_distribution(ratios: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Latest-year counts: by pattern label, and by the 8 raw CFO/CFI/CFF sign patterns (zero rows included)."""
    last = ratios[ratios["is_latest"] == 1]
    lab = (
        last["capital_allocation"]
        .value_counts()
        .rename_axis("pattern_label")
        .reset_index(name="companies")
    )
    lab["share_pct"] = (lab["companies"] / lab["companies"].sum() * 100).round(1)
    sign = last.assign(
        p=[
            sign_label(a, b, c)
            for a, b, c in zip(last["cfo_sign"], last["cfi_sign"], last["cff_sign"])
        ]
    )["p"].value_counts()
    allp = [sign_label(a, b, c) for a in (1, -1) for b in (1, -1) for c in (1, -1)]
    return lab, sign.reindex(allp, fill_value=0).rename_axis(
        "sign_pattern_cfo_cfi_cff"
    ).reset_index(name="companies")


def pattern_changes(ratios: pd.DataFrame) -> pd.DataFrame:
    """Every year-on-year change of capital-allocation pattern (e.g. Reinvestor -> Distress Signal); latest transition flagged."""
    out = []
    for cid, g in ratios.sort_values(["company_id", "fy"]).groupby("company_id"):
        g = g.reset_index(drop=True)
        for i in range(1, len(g)):
            if (
                g.loc[i, "fy"] - g.loc[i - 1, "fy"] == 1
                and g.loc[i, "capital_allocation"] != g.loc[i - 1, "capital_allocation"]
            ):
                out.append(
                    dict(
                        company_id=cid,
                        from_fy=int(g.loc[i - 1, "fy"]),
                        to_fy=int(g.loc[i, "fy"]),
                        from_pattern=g.loc[i - 1, "capital_allocation"],
                        to_pattern=g.loc[i, "capital_allocation"],
                        is_latest_transition=int(i == len(g) - 1),
                    )
                )
    return pd.DataFrame(
        out,
        columns=[
            "company_id",
            "from_fy",
            "to_fy",
            "from_pattern",
            "to_pattern",
            "is_latest_transition",
        ],
    )


def verify_capital_allocation(
    csv: Path, ratios: pd.DataFrame, n_companies: int = 92
) -> None:
    """Day 32 check: capital_allocation.csv covers every company and every company-year of the ratio table."""
    ca = pd.read_csv(csv)
    if (
        ca["company_id"].nunique() != n_companies
        or len(ca) != len(ratios)
        or ca["pattern_label"].isna().any()
    ):
        raise ValueError(
            f"capital_allocation.csv incomplete: {ca['company_id'].nunique()} companies, {len(ca)} rows (expected {n_companies} / {len(ratios)})"
        )


def build_cashflow_intelligence(
    db_path: Path = ROOT / "data" / "nifty100.db", out_dir: Path = ROOT / "output"
) -> dict:
    """Write cashflow_intelligence (table + xlsx), distress_alerts.csv, capital_allocation_summary.csv and pattern_changes.csv."""
    out_dir.mkdir(exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        ci, hist = build_intelligence(_load(conn))
        ratios = pd.read_sql(
            "SELECT company_id, fy, is_latest, capital_allocation, cfo_sign, cfi_sign, cff_sign FROM financial_ratios",
            conn,
        )
        meta = pd.read_sql(
            "SELECT c.id AS company_id, c.company_name, s.broad_sector AS sector FROM companies c JOIN sectors s ON s.company_id = c.id",
            conn,
        )
        ci = meta.merge(ci, on="company_id").sort_values(["sector", "company_id"])
        ci = ci[REQUIRED + [c for c in ci.columns if c not in REQUIRED]]
        ci.to_sql("cashflow_intelligence", conn, if_exists="replace", index=False)
    verify_capital_allocation(out_dir / "capital_allocation.csv", ratios)
    latest = hist[hist["is_latest_year"] == 1].merge(meta, on="company_id", how="left")
    latest = latest[
        [
            "company_id",
            "company_name",
            "sector",
            "fy",
            "cfo_cr",
            "cff_cr",
            "cfi_cr",
            "net_profit_cr",
            "borrowings_cr",
            "borrowings_change_cr",
            "reason",
        ]
    ]
    latest.to_csv(
        out_dir / "distress_alerts.csv", index=False
    )  # plan: latest-year distress signals
    hist.merge(meta, on="company_id", how="left").to_csv(
        out_dir / "distress_history_3y.csv", index=False
    )  # extra: last 3 years
    lab, signs = capital_distribution(ratios)
    lab.to_csv(out_dir / "capital_allocation_summary.csv", index=False)
    signs.to_csv(out_dir / "capital_allocation_signs.csv", index=False)
    changes = pattern_changes(ratios).merge(
        meta[["company_id", "company_name"]], on="company_id", how="left"
    )
    changes.to_csv(out_dir / "pattern_changes.csv", index=False)
    notes = [
        "cfo_quality_score = mean of the yearly CFO / PAT ratios over the last 5 years (years with PAT <= 0 skipped, each ratio capped to [-3, 6]); High Quality > 1.0, Moderate 0.5-1.0, Accrual Risk < 0.5.",
        "capex_intensity_pct = |investing cash flow| / sales x 100 for the latest year (proxy: investing flow can include non-CapEx items); Asset Light < 3, Moderate 3-8, Capital Intensive > 8.",
        "fcf_conversion_pct = latest-year FCF / operating profit x 100 (FCF = CFO + CFI); the 5-year figure and its tier are in the extra columns.",
        "fcf_cagr_5yr is blank when the base year is <= 0 or history is too short; see fcf_cagr_5yr_flag (TURNAROUND, BOTH_NEGATIVE, DECLINE_TO_LOSS, INSUFFICIENT).",
        "distress_flag = CFO < 0 and CFF > 0 in the latest year; deleveraging_flag = CFF < 0 and borrowings lower than the previous year.",
        "Banks, NBFCs and insurers show N/A (Financial) for quality / CapEx / conversion: loan flows sit inside operating cash flow.",
    ]
    wb = load_workbook(
        io.BytesIO(to_excel_bytes(ci.round(2), "Cash Flow Intelligence"))
    )
    ws = wb["Cash Flow Intelligence"]
    hdr = {c.value: c.column for c in ws[1]}
    fills = {
        "High Quality": "C6E0B4",
        "Accrual Risk": "F8CBAD",
        "Efficient": "C6E0B4",
        "CapEx Heavy": "FFE699",
        "Capital Intensive": "FFE699",
        "Asset Light": "C6E0B4",
    }
    for row in ws.iter_rows(min_row=2):
        for col in ("cfo_quality_label", "capex_label", "fcf_conversion_tier"):
            cell = row[hdr[col] - 1]
            if cell.value in fills:
                cell.fill = PatternFill("solid", fgColor=fills[cell.value])
        if row[hdr["distress_flag"] - 1].value == 1:
            row[hdr["distress_flag"] - 1].fill = PatternFill("solid", fgColor="F8CBAD")
    cap = wb.create_sheet("Capital Allocation")
    cap.append(["Pattern (latest year)", "Companies", "Share %"])
    for r in lab.itertuples(index=False):
        cap.append(list(r))
    cap.append([])
    cap.append(["Sign pattern (CFO, CFI, CFF)", "Companies"])
    for r in signs.itertuples(index=False):
        cap.append(list(r))
    cap.column_dimensions["A"].width = 34
    ns = wb.create_sheet("Notes")
    ns.append(["Note"])
    for t in notes:
        ns.append([t])
    ns.column_dimensions["A"].width = 160
    wb.save(out_dir / "cashflow_intelligence.xlsx")
    return {
        "companies": len(ci),
        "high_quality": int((ci.cfo_quality_label == "High Quality").sum()),
        "accrual_risk": int((ci.cfo_quality_label == "Accrual Risk").sum()),
        "distress_latest": int(ci.distress_flag.sum()),
        "pattern_changes": len(changes),
    }


if __name__ == "__main__":
    print(build_cashflow_intelligence())
