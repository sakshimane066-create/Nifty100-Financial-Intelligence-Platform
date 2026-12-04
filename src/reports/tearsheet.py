"""Company tearsheet: exactly 2 A4 pages per company (plan Day 33).

Page 1: navy header bar (name + ticker), 6 KPI tiles in 2 rows of 3, revenue / net-profit bars, ROE-ROCE dual-axis line chart.
Page 2: balance-sheet composition stacked bar, cash-flow waterfall (latest year), cash-flow intelligence, pros (green) and cons (red), capital-allocation badge.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.reports import common as c
from src.reports.common import BODY, DASH, H2, SMALL, UW, ReportData, clip, num

NM = "n/m"  # not meaningful (financial companies)
BADGE = {
    "Reinvestor": "#2E7D32",
    "Shareholder Returns": "#1565C0",
    "Growth Investor": "#00838F",
    "Harvester": "#B26A00",
    "Cash Accumulator": "#6A1B9A",
    "Distress Signal": "#C62828",
    "Cash Burn": "#8E0000",
    "Asset Liquidation": "#E65100",
    "Lending Growth (Financials)": "#546E7A",
}


def _notes(data: ReportData, t: str, hist: pd.DataFrame, last: pd.Series) -> list[str]:
    out = []
    if last["is_financial"]:
        out.append(
            "Financial company: ROCE, D/E and operating margin are not meaningful for banks, NBFCs and insurers (deposits / policyholder funds count as borrowings)."
        )
    if data.bs[data.bs["company_id"] == t].empty:
        out.append(
            "No balance sheet is available in the source data for this company; balance-sheet ratios are blank."
        )
    elif hist["bs_scale_suspect"].sum():
        out.append(
            f"Balance-sheet ratios are blank for {int(hist['bs_scale_suspect'].sum())} year(s): the source balance sheet is on a different scale than the P&L (rule DQ-17)."
        )
    if len(hist) < 5:
        out.append(
            f"Only {len(hist)} years of history are available; long-window growth rates are not computed."
        )
    if isinstance(last["cagr_flags"], str) and last["cagr_flags"]:
        out.append(
            "Growth flags: "
            + last["cagr_flags"].rstrip(";").replace(";", "; ")
            + " (CAGR is not calculated when the base year is zero or negative: TURNAROUND / loss cases)."
        )
    return out


def _bullets(df: pd.DataFrame, colour: str) -> list:
    rows = []
    for r in df.head(5).itertuples():
        sim = " [simulated data]" if getattr(r, "uses_simulated_data", False) else ""
        rows.append(
            Paragraph(
                f"<font color='{colour}'><b>&bull;</b></font> {clip(r.text, 170)}{sim} <font color='#6B7280'>({r.confidence_pct:.0f}%)</font>",
                BODY,
            )
        )
    return rows or [Paragraph(DASH, BODY)]


def build_story(data: ReportData, t: str) -> list:
    """Flowables for one company: page 1 and page 2 (each shrunk to fit its frame)."""
    co = data.company(t)
    sector, sub = data.sector_of(t)
    hist = data.ratios[data.ratios["company_id"] == t].sort_values("fy")
    last = data.latest(t)
    fin = bool(last["is_financial"])

    bar = Table(
        [[Paragraph(clip(co["company_name"], 80), c.WH1), Paragraph(clip(t), c.WTK)]],
        colWidths=[UW - 4.2 * cm, 4.2 * cm],
    )
    bar.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), c.NAVY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                ("LEFTPADDING", (0, 0), (0, 0), 10),
                ("RIGHTPADDING", (-1, 0), (-1, 0), 10),
            ]
        )
    )
    kpis = [
        ("ROE", num(last["return_on_equity_pct"], 1, "%")),
        ("ROCE", NM if fin else num(last["roce_pct"], 1, "%")),
        ("Net profit margin", num(last["net_profit_margin_pct"], 1, "%")),
        ("Debt / equity", NM if fin else num(last["debt_to_equity"], 2, "x")),
        ("Revenue CAGR 5Y", num(last["revenue_cagr_5y"], 1, "%")),
        (
            "Free cash flow (Rs Cr)",
            NM if fin else num(last["free_cash_flow_cr"], 0, "", True),
        ),
    ]
    page1 = [
        bar,
        Spacer(1, 3),
        Paragraph(
            f"{clip(sector)} - {clip(sub)}  |  FY{int(last['fy'])}  |  {len(hist)} years of data  |  Composite quality score {num(last['composite_quality_score'], 0)}/100",
            SMALL,
        ),
        Spacer(1, 4),
        Paragraph(clip(co["about_company"], 400), BODY),
        Spacer(1, 6),
        c.tile_table(kpis, cols=3),
    ]
    notes = _notes(data, t, hist, last)
    if notes:
        page1 += [
            Spacer(1, 4),
            Paragraph(
                "<b>Data notes:</b> " + " ".join(clip(n, 240) for n in notes), SMALL
            ),
        ]
    chart2 = (
        c.chart_lines(hist, {"return_on_equity_pct": "ROE %"}, "Return on equity (%)")
        if fin or hist["roce_pct"].isna().all()
        else c.chart_dual(
            hist,
            ("return_on_equity_pct", "ROE %"),
            ("roce_pct", "ROCE %"),
            "ROE and ROCE (%) - dual axis",
        )
    )
    page1 += [
        Spacer(1, 6),
        c.img(
            c.chart_bars(
                hist,
                {"sales_cr": "Revenue", "net_profit_cr": "Net profit"},
                "Revenue and net profit, 10 years (Rs Cr)",
            ),
            UW,
        ),
        Spacer(1, 4),
        c.img(chart2, UW),
    ]

    bs = data.bs[data.bs["company_id"] == t].sort_values("fy").copy()
    bs["equity"] = bs["equity_capital"] + bs["reserves"]
    bs = bs[~bs["year"].str.endswith("-09")]  # drop the interim Sep-2024 balance sheet
    cf = data.cf[data.cf["company_id"] == t].sort_values("fy")
    cfi = data.cfi[data.cfi["company_id"] == t]
    cfi = cfi.iloc[0] if len(cfi) else None
    bs_chart = (
        c.chart_bars(
            bs,
            {
                "equity": "Equity + reserves",
                "borrowings": "Borrowings",
                "other_liabilities": "Other liabilities",
            },
            "Balance sheet composition (Rs Cr)",
            w=8.6,
            h=6.6,
            stacked=True,
        )
        if not bs.empty and hist["bs_scale_suspect"].sum() <= 3
        else None
    )
    wf = None
    if len(cf):
        z = cf.iloc[-1]
        wf = c.chart_waterfall(
            [
                ("CFO", z["operating_activity"]),
                ("CFI", z["investing_activity"]),
                ("CFF", z["financing_activity"]),
            ],
            "Net cash flow",
            f"Cash flow waterfall FY{int(z['fy'])} (Rs Cr)",
        )
    charts = Table(
        [[c.img(bs_chart, UW / 2 - 6), c.img(wf, UW / 2 - 6)]],
        colWidths=[UW / 2, UW / 2],
    )
    charts.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )

    label = (
        cfi["capital_allocation_label"]
        if cfi is not None
        else last["capital_allocation"]
    )
    badge = Table(
        [
            [
                Paragraph(
                    f"<font color='white'><b>Capital allocation: {clip(label)}</b></font>",
                    c.TILE_L,
                )
            ]
        ],
        colWidths=[UW],
    )
    badge.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, -1),
                    colors.HexColor(BADGE.get(label, "#546E7A")),
                ),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    page2 = [
        bar,
        Spacer(1, 4),
        Paragraph("Balance sheet, cash flow and quality", c.H1),
        Spacer(1, 2),
        charts,
        Spacer(1, 2),
        badge,
        Paragraph("Cash flow intelligence", H2),
    ]
    if cfi is not None:
        icr = (
            last["interest_coverage_display"]
            if isinstance(last["interest_coverage_display"], str)
            and last["interest_coverage_display"]
            else DASH
        )
        rows = [
            [
                "Earnings quality (avg CFO / PAT, 5Y)",
                f"{cfi['cfo_quality_label']}  ({num(cfi['cfo_quality_score'], 2, 'x')})",
                "CapEx intensity (latest)",
                f"{cfi['capex_label']}  ({num(cfi['capex_intensity_pct'], 1, '%')})",
            ],
            [
                "FCF conversion (latest / 5Y tier)",
                f"{num(cfi['fcf_conversion_pct'], 0, '%')}  /  {cfi['fcf_conversion_tier']}",
                "FCF CAGR 5Y / 10Y",
                f"{num(cfi['fcf_cagr_5yr'], 1, '%')}  /  {num(cfi['fcf_cagr_10yr'], 1, '%')}",
            ],
            [
                "Distress signal (latest year)",
                "YES: CFO < 0 funded by financing" if cfi["distress_flag"] else "No",
                "Deleveraging (latest)",
                "Yes" if cfi["deleveraging_flag"] else "No",
            ],
            [
                "Interest coverage",
                NM if fin else icr,
                "Revenue / profit CAGR 5Y",
                f"{num(last['revenue_cagr_5y'], 1, '%')}  /  {num(last['pat_cagr_5y'], 1, '%')}",
            ],
        ]
        page2.append(
            c.data_table(
                ["Metric", "Result", "Metric", "Result"],
                rows,
                [4.6, 4.4, 4.0, 4.6],
                font=7.2,
            )
        )
    gen = data.pros_cons[data.pros_cons["company_id"] == t].sort_values(
        "confidence_pct", ascending=False
    )
    pc = Table(
        [
            [Paragraph("<b>Pros</b>", BODY), Paragraph("<b>Cons</b>", BODY)],
            [
                _bullets(gen[gen["type"] == "pro"], "#2E7D32"),
                _bullets(gen[gen["type"] == "con"], "#C62828"),
            ],
        ],
        colWidths=[UW / 2, UW / 2],
    )
    pc.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (0, 0), colors.HexColor("#E8F5E9")),
                ("BACKGROUND", (1, 0), (1, 0), colors.HexColor("#FDECEA")),
                ("BOX", (0, 0), (-1, -1), 0.4, c.GREY),
                ("INNERGRID", (0, 0), (-1, -1), 0.3, c.GREY),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    page2 += [
        Paragraph("Pros and cons (rule-based)", H2),
        pc,
        Spacer(1, 5),
        Paragraph(
            "Rules are KPI thresholds applied to this company's financial history; the percentage is rule confidence. They are screening aids, not investment advice. "
            "Source: Screener.in / BSE filings supplied by Bluestock; all figures in Rs Crore unless stated. Market data (valuation multiples, dividend yield) is SIMULATED and is marked where used.",
            SMALL,
        ),
    ]
    return [c.fit(page1), PageBreak(), c.fit(page2)]


def make_tearsheet(data: ReportData, t: str, out_dir: Path) -> Path:
    """Write <TICKER>_tearsheet.pdf and return its path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{t.replace('&', '_').replace('/', '_')}_tearsheet.pdf"
    name = data.company(t)["company_name"]
    doc = SimpleDocTemplate(
        str(path),
        pagesize=c.A4,
        leftMargin=c.MARGIN,
        rightMargin=c.MARGIN,
        topMargin=c.MARGIN + 0.2 * cm,
        bottomMargin=c.MARGIN + 0.2 * cm,
        title=f"{name} - Tearsheet",
        author="N100 Financial Intelligence Platform",
        subject=f"{t} company tearsheet",
    )
    deco = c.page_decor(f"{t} - Company Tearsheet")
    doc.build(build_story(data, t), onFirstPage=deco, onLaterPages=deco)
    return path
