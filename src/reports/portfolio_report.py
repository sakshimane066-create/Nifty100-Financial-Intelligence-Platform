"""Portfolio summary (plan Day 35): one page per company, alphabetical by ticker, top 6 KPIs with year-on-year trend arrows."""

from __future__ import annotations

from pathlib import Path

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
from src.reports.common import BODY, DASH, H1, H2, SMALL, UW, ReportData, clip, num

NM = "n/m"
FLAT_TOL = 0.02  # "flat within 2%"
# label, column, decimals, suffix, higher_is_better, not meaningful for financials
KPIS = [
    ("ROE", "return_on_equity_pct", 1, "%", True, False),
    ("ROCE", "roce_pct", 1, "%", True, True),
    ("Net profit margin", "net_profit_margin_pct", 1, "%", True, False),
    ("Debt / equity", "debt_to_equity", 2, "x", False, True),
    ("Revenue CAGR 5Y", "revenue_cagr_5y", 1, "%", True, False),
    ("Quality score", "composite_quality_score", 0, "", True, False),
]


def company_page(data: ReportData, t: str) -> list:
    """One page: identity, top-6 KPI table with year-on-year arrows (up improved / down declined / right flat within 2%), mini chart, top pros and cons."""
    co, last = data.company(t), data.latest(t)
    sector, sub = data.sector_of(t)
    hist = data.ratios[data.ratios["company_id"] == t].sort_values("fy")
    fin = bool(last["is_financial"])
    rows = [
        [
            Paragraph("<b>KPI</b>", BODY),
            Paragraph("<b>Latest</b>", BODY),
            Paragraph("<b>Previous year</b>", BODY),
            Paragraph("<b>Trend</b>", BODY),
        ]
    ]
    for label, col, nd, suf, hib, nm_fin in KPIS:
        s = hist[col].dropna()
        if fin and nm_fin:
            rows.append(
                [
                    Paragraph(label, BODY),
                    Paragraph(NM, BODY),
                    Paragraph(NM, BODY),
                    Paragraph(NM, BODY),
                ]
            )
            continue
        d = c.trend_direction(s, 1, FLAT_TOL)
        good = (d == "up") == hib
        rows.append(
            [
                Paragraph(label, BODY),
                Paragraph(num(s.iloc[-1] if len(s) else None, nd, suf), BODY),
                Paragraph(num(s.iloc[-2] if len(s) > 1 else None, nd, suf), BODY),
                c.arrow(d, good),
            ]
        )
    tt = Table(rows, colWidths=[UW * 0.34, UW * 0.22, UW * 0.24, UW * 0.20])
    tt.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), c.LIGHT),
                ("LINEBELOW", (0, 0), (-1, -1), 0.25, c.GREY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    gen = data.pros_cons[data.pros_cons["company_id"] == t].sort_values(
        "confidence_pct", ascending=False
    )

    def col(kind: str, colour: str) -> list:
        return [
            Paragraph(
                f"<font color='{colour}'><b>&bull;</b></font> " + clip(r.text, 150),
                BODY,
            )
            for r in gen[gen["type"] == kind].head(2).itertuples()
        ] or [Paragraph(DASH, BODY)]

    pc = Table(
        [
            [Paragraph("<b>Pros</b>", BODY), Paragraph("<b>Cons</b>", BODY)],
            [col("pro", "#2E7D32"), col("con", "#C62828")],
        ],
        colWidths=[UW / 2, UW / 2],
    )
    pc.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOX", (0, 0), (-1, -1), 0.4, c.GREY),
                ("INNERGRID", (0, 0), (-1, -1), 0.3, c.GREY),
                ("BACKGROUND", (0, 0), (-1, 0), c.LIGHT),
            ]
        )
    )
    bar = Table(
        [[Paragraph(clip(co["company_name"], 70), c.WH1), Paragraph(clip(t), c.WTK)]],
        colWidths=[UW - 4.2 * cm, 4.2 * cm],
    )
    bar.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), c.NAVY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (0, 0), 10),
                ("RIGHTPADDING", (-1, 0), (-1, 0), 10),
            ]
        )
    )
    return [
        bar,
        Spacer(1, 3),
        Paragraph(f"{clip(sector)} - {clip(sub)}  |  FY{int(last['fy'])}", SMALL),
        Spacer(1, 8),
        Paragraph("Top 6 KPIs and year-on-year trend", H2),
        tt,
        Paragraph(
            "Arrow: up = value rose, down = value fell, right = flat (within 2%). Green = favourable move, red = unfavourable (for D/E a fall is favourable).",
            SMALL,
        ),
        Spacer(1, 8),
        c.img(
            c.chart_bars(
                hist,
                {"sales_cr": "Revenue", "net_profit_cr": "Net profit"},
                "Revenue and net profit (Rs Cr)",
                h=6.2,
            ),
            UW,
        ),
        Paragraph("Rule-based pros and cons", H2),
        pc,
    ]


def make_portfolio_report(
    data: ReportData, out_dir: Path, tickers: list[str] | None = None
) -> Path:
    """Write portfolio_summary.pdf (one page per company, alphabetical by ticker)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "portfolio_summary.pdf"
    story = []
    for i, t in enumerate(sorted(tickers or data.tickers())):
        story += ([PageBreak()] if i else []) + [c.fit(company_page(data, t))]
    doc = SimpleDocTemplate(
        str(path),
        pagesize=c.A4,
        leftMargin=c.MARGIN,
        rightMargin=c.MARGIN,
        topMargin=c.MARGIN + 0.2 * cm,
        bottomMargin=c.MARGIN + 0.2 * cm,
        title="Nifty 100 portfolio summary",
        author="N100 Financial Intelligence Platform",
    )
    deco = c.page_decor("Portfolio Summary")
    doc.build(story, onFirstPage=deco, onLaterPages=deco)
    return path
