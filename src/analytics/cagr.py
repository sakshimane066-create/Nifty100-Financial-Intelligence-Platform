"""CAGR engine: compound growth with the edge-case flags (TURNAROUND, DECLINE_TO_LOSS, BOTH_NEGATIVE, ZERO_BASE, INSUFFICIENT)."""

from __future__ import annotations

import pandas as pd

FLAG_OK = ""


def cagr(base: float | None, end: float | None, n: int) -> tuple[float | None, str]:
    """CAGR % between two values over n years, with the edge-case flag from the decision table."""
    if base is None or end is None or pd.isna(base) or pd.isna(end):
        return None, "INSUFFICIENT"
    if base == 0:
        return None, "ZERO_BASE"
    if base < 0:
        return None, "TURNAROUND" if end > 0 else "BOTH_NEGATIVE"
    if end < 0:
        return None, "DECLINE_TO_LOSS"
    return ((end / base) ** (1 / n) - 1) * 100, FLAG_OK


def growth(
    df: pd.DataFrame, col: str, n: int, label: str, log: list
) -> tuple[pd.Series, pd.Series]:
    """CAGR of `col` over n fiscal years, matched on (company_id, fy - n)."""
    base = df[["company_id", "fy", col]].copy()
    base["fy"] = base["fy"] + n
    m = df[["company_id", "fy", col]].merge(
        base, on=["company_id", "fy"], how="left", suffixes=("", "_base")
    )
    vals, flags = [], []
    for cid, fy, end, b in zip(m["company_id"], m["fy"], m[col], m[f"{col}_base"]):
        v, f = cagr(b, end, n)
        vals.append(v)
        flags.append(f)
        if f in ("TURNAROUND", "DECLINE_TO_LOSS", "BOTH_NEGATIVE", "ZERO_BASE"):
            log.append(f"{cid} FY{fy} {label}: {f} (base={b}, end={end})")
    return pd.Series(vals, index=df.index, dtype="float"), pd.Series(
        flags, index=df.index
    )
