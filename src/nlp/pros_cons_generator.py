"""Rule-based pros/cons generator: the 12 pro rules and 12 con rules of the Sprint 5 plan (Day 30), plus sector-relative fallbacks.

Confidence = 60 + 35 x signal strength (0.03-1), so every emitted entry is above 60%. Rules whose metric is not meaningful for banks,
NBFCs and insurers (FCF, D/E, ICR, OPM, ROCE, net debt) skip financial companies.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

MIN_CONF = 61.0  # every emitted entry has confidence > 60%


@dataclass(frozen=True)
class Rule:
    """One rule: `test` returns a strength in (0, 1] when it fires, else None."""

    rule_id: str
    kind: str  # "pro" | "con"
    test: Callable[[pd.Series], float | None]
    text: Callable[[pd.Series], str]
    non_financial_only: bool = False
    simulated: bool = False  # uses the simulated market dataset


def _s(x: float, lo: float, hi: float) -> float:
    """Strength 0.03..1 of x moving from lo (threshold) to hi (very strong)."""
    return float(np.clip((x - lo) / (hi - lo), 0.03, 1.0))


def _ok(*vals) -> bool:
    return all(v is not None and not pd.isna(v) for v in vals)


def _run(seq, cmp) -> bool:
    """True if every consecutive pair satisfies cmp(newer, older); needs >= 2 clean values."""
    return (
        seq is not None
        and len(seq) >= 2
        and all(cmp(a, b) for a, b in zip(seq[1:], seq[:-1]))
    )


PRO_RULES = [
    Rule(
        "PRO_01_ROE_ABOVE_20_SUSTAINED",
        "pro",
        lambda f: (
            _s(min(f.roe_last3), 20, 40)
            if f.roe_last3 is not None and min(f.roe_last3) > 20
            else None
        ),
        lambda f: "Consistently high return on equity above 20% demonstrates exceptional capital efficiency",
    ),
    Rule(
        "PRO_02_FCF_POSITIVE_5Y",
        "pro",
        lambda f: (
            float(np.clip(0.5 + 0.1 * (f.fcf_pos_run - 5), 0.5, 1))
            if f.fcf_pos_run >= 5
            else None
        ),
        lambda f: "Strong free cash flow generation over 5 years signals healthy business fundamentals",
        True,
    ),
    # plan says D/E = 0; no non-financial company has exactly zero borrowings, so "debt free" means D/E <= 0.05 (same as the Debt-Free screener preset)
    Rule(
        "PRO_03_DEBT_FREE",
        "pro",
        lambda f: (
            (0.9 if f.debt_to_equity == 0 else 0.8)
            if _ok(f.debt_to_equity) and f.debt_to_equity <= 0.05
            else None
        ),
        lambda f: "Debt-free balance sheet provides financial flexibility and eliminates interest burden",
        True,
    ),
    Rule(
        "PRO_04_REVENUE_CAGR_15",
        "pro",
        lambda f: (
            _s(f.revenue_cagr_5y, 15, 30)
            if _ok(f.revenue_cagr_5y) and f.revenue_cagr_5y > 15
            else None
        ),
        lambda f: "Revenue growing at above 15% CAGR over 5 years reflects strong business momentum",
    ),
    Rule(
        "PRO_05_OPM_ABOVE_25",
        "pro",
        lambda f: (
            _s(f.opm_latest, 25, 50)
            if _ok(f.opm_latest) and f.opm_latest > 25
            else None
        ),
        lambda f: "Operating profit margin above 25% indicates strong pricing power and cost discipline",
        True,
    ),
    Rule(
        "PRO_06_PAT_CAGR_20",
        "pro",
        lambda f: (
            _s(f.pat_cagr_5y, 20, 50)
            if _ok(f.pat_cagr_5y) and f.pat_cagr_5y > 20
            else None
        ),
        lambda f: "Net profit compounding at above 20% over 5 years creates significant shareholder value",
    ),
    Rule(
        "PRO_07_ICR_OVER_10_OR_DEBT_FREE",
        "pro",
        lambda f: (
            0.9
            if f.debt_free_interest
            else (
                _s(f.interest_coverage, 10, 50)
                if _ok(f.interest_coverage) and f.interest_coverage > 10
                else None
            )
        ),
        lambda f: "Very high interest coverage ratio reflects negligible financial stress from debt servicing",
        True,
    ),
    Rule(
        "PRO_08_DIVIDEND_YIELD_FCF",
        "pro",
        lambda f: (
            _s(f.dividend_yield, 2, 4.5)
            if _ok(f.dividend_yield, f.fcf_latest)
            and f.dividend_yield > 2
            and f.fcf_latest > 0
            else None
        ),
        lambda f: "Consistent dividend yield above 2% backed by positive free cash flow",
        True,
        True,
    ),
    Rule(
        "PRO_09_EPS_CAGR_15",
        "pro",
        lambda f: (
            _s(f.eps_cagr_5y, 15, 40)
            if _ok(f.eps_cagr_5y) and f.eps_cagr_5y > 15
            else None
        ),
        lambda f: "Earnings per share growing above 15% CAGR indicates strong earnings quality and compounding",
    ),
    Rule(
        "PRO_10_ROE_IMPROVING_3Y",
        "pro",
        lambda f: (
            _s(f.roe_last4[-1] - f.roe_last4[0], 0, 10)
            if _run(f.roe_last4, lambda a, b: a > b) and len(f.roe_last4) == 4
            else None
        ),
        lambda f: "Return on equity improving for 3 consecutive years shows strengthening business quality",
    ),
    # the plan's label says "Revenue CAGR > PAT CAGR" but its text (and the concept of operating leverage) means profit growing FASTER than revenue
    Rule(
        "PRO_11_OPERATING_LEVERAGE",
        "pro",
        lambda f: (
            _s(f.pat_cagr_5y - f.revenue_cagr_5y, 0, 15)
            if _ok(f.pat_cagr_5y, f.revenue_cagr_5y)
            and f.revenue_cagr_5y > 0
            and f.pat_cagr_5y > f.revenue_cagr_5y
            else None
        ),
        lambda f: "Revenue growing slower than profits shows improving operating leverage and scale benefits",
    ),
    Rule(
        "PRO_12_ASSETS_UP_DEBT_DOWN",
        "pro",
        lambda f: (
            0.6
            if _ok(f.assets_change, f.debt_change)
            and f.assets_change > 0
            and f.debt_change < 0
            else None
        ),
        lambda f: "Growing asset base funded by internal accruals reflects self-sustaining growth",
        True,
    ),
]
CON_RULES = [
    Rule(
        "CON_01_HIGH_DE_NON_FINANCIAL",
        "con",
        lambda f: (
            _s(f.debt_to_equity, 2, 6)
            if _ok(f.debt_to_equity) and f.debt_to_equity > 2.0
            else None
        ),
        lambda f: f"Debt-to-equity ratio of {f.debt_to_equity:.2f}x is elevated for a non-financial company and warrants monitoring",
        True,
    ),
    Rule(
        "CON_02_FCF_NEGATIVE_3Y",
        "con",
        lambda f: 0.8 if f.fcf_neg_run >= 3 else None,
        lambda f: "Free cash flow negative for 3 consecutive years raises concern about cash generation quality",
        True,
    ),
    Rule(
        "CON_03_OPM_DECLINING_3Y",
        "con",
        lambda f: (
            _s(f.opm_last4[0] - f.opm_last4[-1], 0, 10)
            if _run(f.opm_last4, lambda a, b: a < b) and len(f.opm_last4) == 4
            else None
        ),
        lambda f: "Operating margins declining for 3 consecutive years suggest pricing or cost pressure",
        True,
    ),
    Rule(
        "CON_04_NET_LOSS",
        "con",
        lambda f: 0.9 if _ok(f.net_profit_latest) and f.net_profit_latest < 0 else None,
        lambda f: "Company reported a net loss in the most recent financial year",
    ),
    Rule(
        "CON_05_REVENUE_DECLINING_2Y",
        "con",
        lambda f: (
            _s((f.sales_last3[0] - f.sales_last3[-1]) / f.sales_last3[0] * 100, 0, 20)
            if _run(f.sales_last3, lambda a, b: a < b)
            and len(f.sales_last3) == 3
            and f.sales_last3[0] > 0
            else None
        ),
        lambda f: "Revenue contraction over 2 consecutive years indicates demand weakness or market share loss",
    ),
    Rule(
        "CON_06_ICR_BELOW_1_5",
        "con",
        lambda f: (
            _s(1.5 - f.interest_coverage, 0, 1.5)
            if _ok(f.interest_coverage) and f.interest_coverage < 1.5
            else None
        ),
        lambda f: "Interest coverage ratio below 1.5x indicates the company is at risk of not meeting its debt obligations",
        True,
    ),
    Rule(
        "CON_07_PAYOUT_OVER_100",
        "con",
        lambda f: (
            _s(f.payout_latest, 100, 200)
            if _ok(f.payout_latest) and f.payout_latest > 100
            else None
        ),
        lambda f: "Dividend payout ratio above 100% means the company is paying dividends from reserves, which is unsustainable",
    ),
    Rule(
        "CON_08_DE_RISING_3Y",
        "con",
        lambda f: (
            _s(f.de_last4[-1] - f.de_last4[0], 0, 1.0)
            if _run(f.de_last4, lambda a, b: a > b) and len(f.de_last4) == 4
            else None
        ),
        lambda f: "Rising debt-to-equity ratio over 3 years suggests increasing financial leverage risk",
        True,
    ),
    Rule(
        "CON_09_EPS_DECLINING_3Y",
        "con",
        lambda f: (
            0.75
            if _run(f.eps_last4, lambda a, b: a < b) and len(f.eps_last4) == 4
            else None
        ),
        lambda f: "Earnings per share declining for 3 consecutive years reflects deteriorating profitability",
    ),
    Rule(
        "CON_10_ROCE_BELOW_10",
        "con",
        lambda f: (
            _s(10 - f.roce_pct, 0, 10) if _ok(f.roce_pct) and f.roce_pct < 10 else None
        ),
        lambda f: "Return on capital employed below 10% suggests the business is not generating sufficient returns on invested capital",
        True,
    ),
    Rule(
        "CON_11_NET_DEBT_OVER_3X_EBITDA",
        "con",
        lambda f: (
            _s(f.net_debt_ebitda, 3, 8)
            if _ok(f.net_debt_ebitda) and f.net_debt_ebitda > 3
            else None
        ),
        lambda f: "Net debt exceeding 3 times EBITDA is a high leverage ratio and limits financial flexibility",
        True,
    ),
    Rule(
        "CON_12_REVENUE_CAGR_BELOW_5",
        "con",
        lambda f: (
            _s(5 - f.revenue_cagr_5y, 0, 10)
            if _ok(f.revenue_cagr_5y) and f.revenue_cagr_5y < 5
            else None
        ),
        lambda f: "Revenue growing at below 5% over 5 years lags inflation and suggests limited business momentum",
    ),
]
RULES = PRO_RULES + CON_RULES
REL_METRICS = {
    "return_on_equity_pct": ("return on equity", True),
    "net_profit_margin_pct": ("net profit margin", True),
    "revenue_cagr_5y": ("5-year sales growth", True),
    "pat_cagr_5y": ("5-year profit growth", True),
    "roce_pct": ("return on capital employed", True),
    "debt_to_equity": ("leverage (D/E)", False),
}


def _tail(g: pd.DataFrame, col: str, n: int):
    """Last n yearly values of `col` as a list if they are consecutive fiscal years and complete, else None."""
    t = g.tail(n)
    if len(t) < n or t[col].isna().any() or (t["fy"].diff().dropna() != 1).any():
        return None
    return t[col].astype(float).tolist()


def _run_len(s: pd.Series, positive: bool) -> int:
    """Length of the current run (ending at the latest year) of positive / negative values."""
    n = 0
    for v in s[::-1]:
        if pd.isna(v) or (v <= 0 if positive else v >= 0):
            break
        n += 1
    return n


def build_features(conn: sqlite3.Connection) -> pd.DataFrame:
    """One feature row per company from the ratio history and a few raw tables."""
    r = pd.read_sql("SELECT * FROM financial_ratios ORDER BY company_id, fy", conn)
    pl = pd.read_sql("SELECT company_id, fy, interest FROM profitandloss", conn)
    bs = pd.read_sql(
        "SELECT company_id, fy, total_assets, borrowings FROM balancesheet WHERE year NOT LIKE '%-09'",
        conn,
    )
    mc = pd.read_sql(
        "SELECT company_id, year AS fy, dividend_yield_pct FROM market_cap", conn
    )
    rows = []
    for cid, g in r.groupby("company_id"):
        g = g.sort_values("fy").reset_index(drop=True)
        last = g.iloc[-1]
        p, b = pl[(pl["company_id"] == cid)].sort_values("fy"), bs[
            bs["company_id"] == cid
        ].sort_values("fy")
        interest = p["interest"].iloc[-1] if len(p) else np.nan
        dy = mc[(mc["company_id"] == cid) & (mc["fy"] <= last["fy"])].sort_values("fy")[
            "dividend_yield_pct"
        ]
        assets_change = (
            (b["total_assets"].iloc[-1] - b["total_assets"].iloc[-2])
            if len(b) >= 2
            else np.nan
        )
        debt_change = (
            (b["borrowings"].iloc[-1] - b["borrowings"].iloc[-2])
            if len(b) >= 2
            else np.nan
        )
        rows.append(
            dict(
                company_id=cid,
                is_financial=int(last["is_financial"]),
                years=len(g),
                roe_last3=_tail(g, "return_on_equity_pct", 3),
                roe_last4=_tail(g, "return_on_equity_pct", 4),
                opm_last4=_tail(g, "operating_profit_margin_pct", 4),
                de_last4=_tail(g, "debt_to_equity", 4),
                eps_last4=_tail(g, "earnings_per_share", 4),
                sales_last3=_tail(g, "sales_cr", 3),
                fcf_pos_run=_run_len(g["free_cash_flow_cr"], True),
                fcf_neg_run=_run_len(g["free_cash_flow_cr"], False),
                fcf_latest=last["free_cash_flow_cr"],
                debt_free_interest=bool(pd.notna(interest) and interest == 0),
                dividend_yield=dy.iloc[-1] if len(dy) else np.nan,
                assets_change=assets_change,
                debt_change=debt_change,
                opm_latest=last["operating_profit_margin_pct"],
                payout_latest=last["dividend_payout_ratio_pct"],
                net_profit_latest=last["net_profit_cr"],
                net_debt_ebitda=last["net_debt_to_ebitda"],
                **{
                    c: last[c]
                    for c in [
                        "roce_pct",
                        "debt_to_equity",
                        "revenue_cagr_5y",
                        "pat_cagr_5y",
                        "eps_cagr_5y",
                        "net_profit_margin_pct",
                        "interest_coverage",
                        "return_on_equity_pct",
                    ]
                },
            )
        )
    return pd.DataFrame(rows)


def _relative(df: pd.DataFrame, sectors: pd.Series) -> pd.DataFrame:
    """Within-sector percentile (1 = best) for the relative metrics."""
    out = df[["company_id"]].copy()
    out["sector"] = out["company_id"].map(sectors)
    for col, (_, hb) in REL_METRICS.items():
        v = df[col] if hb else -df[col]
        out[col] = v.groupby(out["sector"]).rank(pct=True)
    return out


def generate(features: pd.DataFrame, sectors: pd.Series) -> pd.DataFrame:
    """Long table: company_id, type, rule_id, text, confidence_pct (+ uses_simulated_data). Every company gets at least one pro and one con."""
    rel = _relative(features, sectors).set_index("company_id")
    out = []
    for _, f in features.iterrows():
        entries: dict[str, list] = {"pro": [], "con": []}
        for rule in RULES:
            if rule.non_financial_only and f.is_financial:
                continue
            try:
                s = rule.test(f)
            except (
                TypeError,
                ValueError,
                IndexError,
                ZeroDivisionError,
            ):  # missing input -> rule does not fire
                s = None
            if s is not None:
                entries[rule.kind].append(
                    (rule.rule_id, rule.text(f), round(60 + 35 * s, 1), rule.simulated)
                )
        for kind in entries:
            entries[kind].sort(key=lambda e: -e[2])
        r = rel.loc[f.company_id, list(REL_METRICS)].dropna()
        if not entries["pro"] and len(r) and r.max() > 0.5:
            m, pct = r.idxmax(), r.max()
            entries["pro"].append(
                (
                    "REL_01_SECTOR_STRENGTH",
                    f"Above the sector median on {REL_METRICS[m][0]} (sector percentile {pct * 100:.0f})",
                    round(MIN_CONF + 20 * (pct - 0.5), 1),
                    False,
                )
            )
        if not entries["con"] and len(r) and r.min() < 0.5:
            m, pct = r.idxmin(), r.min()
            entries["con"].append(
                (
                    "REL_02_SECTOR_WEAKNESS",
                    f"Below the sector median on {REL_METRICS[m][0]} (sector percentile {pct * 100:.0f})",
                    round(MIN_CONF + 20 * (0.5 - pct), 1),
                    False,
                )
            )
        if not entries["pro"]:
            entries["pro"].append(
                (
                    "REL_03_GENERIC",
                    "Company is a constituent of the Nifty 100 index",
                    MIN_CONF,
                    False,
                )
            )
        if not entries["con"]:
            n_missing = int(
                f[["roce_pct", "debt_to_equity", "return_on_equity_pct"]].isna().sum()
            )
            entries["con"].append(
                (
                    "REL_04_DATA_GAP",
                    (
                        f"{n_missing} balance-sheet-based ratios are unavailable, which limits the analysis"
                        if n_missing
                        else "No significant weakness identified against the rules; monitor valuation"
                    ),
                    MIN_CONF,
                    False,
                )
            )
        for kind, lst in entries.items():
            for rid, text, conf, sim in lst:
                out.append(
                    dict(
                        company_id=f.company_id,
                        type=kind,
                        rule_id=rid,
                        text=text,
                        confidence_pct=max(conf, MIN_CONF),
                        uses_simulated_data=sim,
                    )
                )
    return pd.DataFrame(out)
