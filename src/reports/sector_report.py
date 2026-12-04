"""Sector reports (plan Day 34): a summary page with median KPIs, then every company in the sector with 8 metrics."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)

from src.reports import common as c
from src.reports.common import H1, H2, SMALL, UW, ReportData, clip, num

NM = "n/m"
FIN_NM = ("roce_pct", "debt_to_equity", "operating_profit_margin_pct")
METRICS = [
    ("ROE %", "return_on_equity_pct", 1),
    ("ROCE %", "roce_pct", 1),
    ("Net margin %", "net_profit_margin_pct", 1),
    ("OPM %", "operating_profit_margin_pct", 1),
    ("D/E", "debt_to_equity", 2),
    ("Rev CAGR 5Y %", "revenue_cagr_5y", 1),
    ("PAT CAGR 5Y %", "pat_cagr_5y", 1),
    ("Quality score", "composite_quality_score", 0),
]


def sector_frame(data: ReportData, sector: str) -> pd.DataFrame:
    """Latest-year KPIs for every company in a sector, ranked by quality score."""
    ids = data.sectors.loc[data.sectors["broad_sector"] == sector, "company_id"]
    df = data.ratios[
        (data.ratios["is_latest"] == 1) & data.ratios["company_id"].isin(ids)
    ].merge(data.companies[["id", "company_name"]], left_on="company_id", right_on="id")
    return df.sort_values(
        "composite_quality_score", ascending=False, na_position="last"
    ).reset_index(drop=True)


def filename(sector: str) -> str:
    """<SECTOR>_report.pdf with a filesystem-safe sector name."""
    return f"{re.sub(r'[^A-Za-z0-9]+', '_', sector).strip('_')}_report.pdf"


def build_story(data: ReportData, sector: str) -> list:
    """Flowables for one sector report."""
    df = sector_frame(data, sector)
    fin = sector == "Financials"
    scored = df.dropna(subset=["composite_quality_score"])
    best, worst = (scored.iloc[0], scored.iloc[-1]) if len(scored) else (None, None)
    tiles = [
        ("Companies", str(len(df))),
        ("Median ROE", num(df["return_on_equity_pct"].median(), 1, "%")),
        ("Median net margin", num(df["net_profit_margin_pct"].median(), 1, "%")),
        ("Best in sector", best["company_id"] if best is not None else "-"),
        ("Weakest in sector", worst["company_id"] if worst is not None else "-"),
        ("Median quality score", num(df["composite_quality_score"].median(), 0)),
    ]
    med_rows = []
    for lab, col, nd in METRICS:
        nm = fin and col in FIN_NM
        med_rows.append(
            [lab]
            + [
                NM if nm else num(q, nd)
                for q in (
                    df[col].median(),
                    df[col].quantile(0.25),
                    df[col].quantile(0.75),
                )
            ]
        )
    hl = (
        {best["company_id"]: "#2E7D32", worst["company_id"]: "#C62828"}
        if best is not None
        else {}
    )
    chart_df = df.dropna(subset=["return_on_equity_pct"])
    page1 = [
        Paragraph(f"{clip(sector)} sector report", H1),
        Paragraph(
            f"{len(df)} Nifty 100 companies  |  latest fiscal year per company  |  generated {date.today():%d %b %Y}",
            SMALL,
        ),
        Spacer(1, 8),
        c.tile_table(tiles, cols=3),
        Paragraph("Sector median KPIs", H2),
        c.data_table(
            ["KPI", "Median", "25th percentile", "75th percentile"],
            med_rows,
            [6, 4, 4, 4],
        ),
    ]
    if fin:
        page1.append(
            Paragraph(
                "Banks, NBFCs and insurers: ROCE, operating margin and D/E are not meaningful for them and are shown as n/m; compare ROE, margin and growth.",
                SMALL,
            )
        )
    if len(chart_df):
        page1 += [
            Spacer(1, 6),
            c.img(
                c.chart_hbar(
                    chart_df["company_id"].tolist(),
                    chart_df["return_on_equity_pct"].round(1).tolist(),
                    "ROE % by company (green = best quality score, red = weakest)",
                    highlight=hl,
                    h=min(9.0, 2.5 + 0.38 * len(chart_df)),
                ),
                UW,
            ),
        ]
    rows = []
    for r in df.itertuples():
        f = bool(r.is_financial)
        rows.append(
            [r.company_id, clip(r.company_name, 34)]
            + [
                NM if (f and col in FIN_NM) else num(getattr(r, col), nd)
                for _, col, nd in METRICS
            ]
        )
    t = c.data_table(
        ["Ticker", "Company"] + [m[0] for m in METRICS],
        rows,
        [2.0, 4.4, 1.4, 1.5, 1.7, 1.4, 1.3, 1.9, 1.9, 1.5],
        font=6.8,
    )
    sty = []
    for i, r in enumerate(df.itertuples(), start=1):
        if best is not None and r.company_id == best["company_id"]:
            sty.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#DDEFDD")))
        if worst is not None and r.company_id == worst["company_id"]:
            sty.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#F8D7D7")))
    t.setStyle(TableStyle(sty))
    return [
        c.fit(page1),
        PageBreak(),
        Paragraph(f"{clip(sector)} - all companies, 8 metrics each", H1),
        Paragraph(
            "Ranked by Composite Quality Score. Green row = best in sector, red row = weakest.",
            SMALL,
        ),
        Spacer(1, 4),
        t,
    ]


def make_sector_report(data: ReportData, sector: str, out_dir: Path) -> Path:
    """Write <SECTOR>_report.pdf."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / filename(sector)
    doc = SimpleDocTemplate(
        str(path),
        pagesize=c.A4,
        leftMargin=c.MARGIN,
        rightMargin=c.MARGIN,
        topMargin=c.MARGIN + 0.2 * cm,
        bottomMargin=c.MARGIN + 0.2 * cm,
        title=f"{sector} sector report",
        author="N100 Financial Intelligence Platform",
    )
    deco = c.page_decor(f"{sector} - Sector Report")
    doc.build(build_story(data, sector), onFirstPage=deco, onLaterPages=deco)
    return path
