"""Shared data loading, native (ReportLab vector) charts and layout blocks for all PDF reports. No matplotlib needed."""

from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import reportlab
from reportlab.graphics.charts.barcharts import HorizontalBarChart, VerticalBarChart
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepInFrame, Paragraph, Table, TableStyle

ROOT = Path(__file__).resolve().parents[2]
_FD = os.path.join(os.path.dirname(reportlab.__file__), "fonts")
for _n, _f in (
    ("Vera", "Vera.ttf"),
    ("VeraBd", "VeraBd.ttf"),
    ("VeraIt", "VeraIt.ttf"),
    ("VeraBI", "VeraBI.ttf"),
):
    pdfmetrics.registerFont(
        TTFont(_n, os.path.join(_FD, _f))
    )  # embedded in every PDF: same look on every machine
pdfmetrics.registerFontFamily(
    "Vera", normal="Vera", bold="VeraBd", italic="VeraIt", boldItalic="VeraBI"
)
F, FB = "Vera", "VeraBd"

NAVY, TEAL, GREY, LIGHT = (
    colors.HexColor("#1F3864"),
    colors.HexColor("#2E86AB"),
    colors.HexColor("#6B7280"),
    colors.HexColor("#F3F4F6"),
)
GREEN, RED, AMBER = (
    colors.HexColor("#2E7D32"),
    colors.HexColor("#C62828"),
    colors.HexColor("#B26A00"),
)
MARGIN = 1.6 * cm
PAGE_W, PAGE_H = A4
UW = PAGE_W - 2 * MARGIN  # usable width; every table's column widths sum to this
FRAME_H = PAGE_H - 2 * MARGIN - 1.0 * cm
MAX_CELL = 200  # cells longer than this are truncated with an ellipsis (risk R-08)
DASH = "-"
FOOTER = "N100 Financial Intelligence Platform  |  CONFIDENTIAL - internal use only  |  Figures in Rs Crore unless stated  |  Market data is SIMULATED"

_ss = getSampleStyleSheet()
H1 = ParagraphStyle(
    "H1",
    parent=_ss["Heading1"],
    fontName=FB,
    fontSize=17,
    leading=20,
    textColor=NAVY,
    spaceAfter=2,
)
H2 = ParagraphStyle(
    "H2",
    parent=_ss["Heading2"],
    fontName=FB,
    fontSize=10.5,
    leading=13,
    textColor=NAVY,
    spaceBefore=6,
    spaceAfter=3,
)
BODY = ParagraphStyle(
    "Body", parent=_ss["BodyText"], fontName=F, fontSize=8, leading=10.6
)
SMALL = ParagraphStyle("Small", parent=BODY, fontSize=6.9, leading=8.8, textColor=GREY)
CELL = ParagraphStyle(
    "Cell", parent=BODY, fontSize=7.5, leading=9.5, wordWrap="CJK"
)  # WORDWRAP: long text wraps instead of overflowing
TILE_L = ParagraphStyle("TileL", parent=SMALL, fontSize=6.8, alignment=1)
TILE_V = ParagraphStyle(
    "TileV",
    parent=BODY,
    fontName=FB,
    fontSize=14,
    leading=17,
    alignment=1,
    textColor=NAVY,
)
WH1 = ParagraphStyle(
    "WH1", parent=H1, textColor=colors.white, fontSize=15, leading=18, spaceAfter=0
)
WTK = ParagraphStyle("WTK", parent=WH1, alignment=2, fontSize=13)


def clip(text: object, n: int = MAX_CELL) -> str:
    """Escape and truncate text for a Paragraph cell."""
    s = "" if text is None or (isinstance(text, float) and pd.isna(text)) else str(text)
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return s if len(s) <= n else s[: n - 3].rstrip() + "..."


def num(v: object, nd: int = 1, suffix: str = "", comma: bool = False) -> str:
    """Format a number; '-' for missing."""
    if v is None or pd.isna(v):
        return DASH
    return f"{v:,.{nd}f}{suffix}" if comma else f"{v:.{nd}f}{suffix}"


@dataclass
class ReportData:
    """All tables the reports need, loaded once."""

    companies: pd.DataFrame
    sectors: pd.DataFrame
    ratios: pd.DataFrame
    pl: pd.DataFrame
    bs: pd.DataFrame
    cf: pd.DataFrame
    pros_cons: pd.DataFrame
    cfi: pd.DataFrame

    @classmethod
    def load(cls, db_path: Path = ROOT / "data" / "nifty100.db") -> "ReportData":
        """Read every table used by the reports."""
        with sqlite3.connect(db_path) as c:

            def q(s):
                return pd.read_sql(s, c)

            return cls(
                q("SELECT * FROM companies"),
                q("SELECT * FROM sectors"),
                q("SELECT * FROM financial_ratios ORDER BY company_id, fy"),
                q("SELECT * FROM profitandloss ORDER BY company_id, fy"),
                q("SELECT * FROM balancesheet ORDER BY company_id, fy"),
                q("SELECT * FROM cashflow ORDER BY company_id, fy"),
                q("SELECT * FROM pros_cons_generated"),
                q("SELECT * FROM cashflow_intelligence"),
            )

    def tickers(self) -> list[str]:
        """Alphabetical tickers."""
        return sorted(self.companies["id"])

    def company(self, t: str) -> pd.Series:
        """Company master row."""
        return self.companies[self.companies["id"] == t].iloc[0]

    def sector_of(self, t: str) -> tuple[str, str]:
        """(broad sector, sub-sector)."""
        r = self.sectors[self.sectors["company_id"] == t].iloc[0]
        return r["broad_sector"], r["sub_sector"]

    def latest(self, t: str) -> pd.Series:
        """Latest-year ratio row."""
        return self.ratios[
            (self.ratios["company_id"] == t) & (self.ratios["is_latest"] == 1)
        ].iloc[0]


# ------------------------------------------------------------------ native charts
_PAL = [
    colors.HexColor("#2E86AB"),
    colors.HexColor("#1F3864"),
    colors.HexColor("#F4A261"),
    colors.HexColor("#8AB17D"),
]
_GRID = colors.HexColor("#E5E7EB")


def _frame(
    w_cm: float, h_cm: float, title: str, labels: list[str]
) -> tuple[Drawing, float, float]:
    w, h = w_cm * 28.35, h_cm * 28.35
    d = Drawing(w, h)
    d.add(String(0, h - 10, title, fontName=FB, fontSize=8.6, fillColor=NAVY))
    x = 0.0
    for i, lab in enumerate(labels):
        d.add(Rect(x, 1, 7, 7, fillColor=_PAL[i % 4], strokeColor=_PAL[i % 4]))
        d.add(String(x + 10, 2, lab, fontName=F, fontSize=6.8, fillColor=GREY))
        x += 24 + 4.4 * len(lab)
    return d, w, h


def _axis(ax, lo: float, hi: float) -> None:
    ax.valueMin, ax.valueMax = lo, hi
    ax.labels.fontName, ax.labels.fontSize = F, 6.3
    ax.labelTextFormat = lambda v: f"{v:,.0f}" if abs(hi - lo) >= 10 else f"{v:,.1f}"
    ax.strokeColor, ax.visibleGrid, ax.gridStrokeColor = (
        colors.HexColor("#CCCCCC"),
        True,
        _GRID,
    )


def _span(
    vals: list[float], stacked_rows: list[list[float]] | None = None
) -> tuple[float, float]:
    lo, hi = min(0.0, min(vals)), max(0.0, max(vals))
    if stacked_rows:
        hi = max(hi, max(sum(c) for c in zip(*stacked_rows)))
    pad = (hi - lo) * 0.06 or 1.0
    return lo - (pad if lo < 0 else 0), hi + pad


def _years(d_: pd.DataFrame) -> list[str]:
    return [f"'{int(v) % 100:02d}" for v in d_["fy"]]


def chart_bars(
    df: pd.DataFrame,
    cols: dict[str, str],
    title: str,
    w: float = 17.4,
    h: float = 6.6,
    stacked: bool = False,
):
    """Grouped or stacked bar chart over fiscal years (None if there is no data)."""
    d_ = df.dropna(subset=list(cols), how="all").tail(11)
    if d_.empty:
        return None
    d, W, H = _frame(w, h, title, list(cols.values()))
    rows = [[float(v) if pd.notna(v) else 0.0 for v in d_[c]] for c in cols]
    ch = VerticalBarChart()
    ch.x, ch.y, ch.width, ch.height = 44, 18, W - 52, H - 42
    ch.data = rows
    ch.categoryAxis.categoryNames = _years(d_)
    (
        ch.categoryAxis.labels.fontName,
        ch.categoryAxis.labels.fontSize,
        ch.categoryAxis.labelAxisMode,
    ) = (F, 6.3, "low")
    if stacked:
        ch.categoryAxis.style = "stacked"
    lo, hi = _span([v for r in rows for v in r], rows if stacked else None)
    _axis(ch.valueAxis, lo, hi)
    for i in range(len(rows)):
        ch.bars[i].fillColor, ch.bars[i].strokeColor = _PAL[i % 4], None
    ch.barSpacing, ch.groupSpacing = 0.5, 6
    d.add(ch)
    return d


def chart_lines(
    df: pd.DataFrame, cols: dict[str, str], title: str, w: float = 17.4, h: float = 5.6
):
    """Line chart (single axis) over fiscal years."""
    d_ = df.tail(11)
    if d_[list(cols)].isna().all().all():
        return None
    d, W, H = _frame(w, h, title, list(cols.values()))
    rows = [[float(v) if pd.notna(v) else None for v in d_[c]] for c in cols]
    flat = [v for r in rows for v in r if v is not None]
    ch = HorizontalLineChart()
    ch.x, ch.y, ch.width, ch.height = 44, 18, W - 52, H - 42
    ch.data = rows
    ch.categoryAxis.categoryNames = _years(d_)
    ch.categoryAxis.labels.fontName, ch.categoryAxis.labels.fontSize = F, 6.3
    lo, hi = _span(flat)
    _axis(ch.valueAxis, min(lo, min(flat)), hi)
    for i in range(len(rows)):
        ch.lines[i].strokeColor, ch.lines[i].strokeWidth, ch.lines[i].symbol = (
            _PAL[i % 4],
            1.6,
            None,
        )
    d.add(ch)
    return d


def _ticks(lo: float, hi: float, n: int = 5) -> list[float]:
    return [lo + (hi - lo) * i / (n - 1) for i in range(n)]


def chart_dual(
    df: pd.DataFrame,
    left: tuple[str, str],
    right: tuple[str, str],
    title: str,
    w: float = 17.4,
    h: float = 5.8,
):
    """Dual-axis line chart: `left` series on the left axis, `right` series on the right axis (each (column, label))."""
    d_ = df.tail(11).reset_index(drop=True)
    if d_[[left[0], right[0]]].isna().all().all():
        return None
    d, W, H = _frame(
        w, h, title, [left[1] + " (left axis)", right[1] + " (right axis)"]
    )
    x0, y0, pw, ph = 46, 18, W - 100, H - 42
    n = len(d_)
    xs = [x0 + (i + 0.5) * pw / n for i in range(n)]
    for k, (col, side) in enumerate(((left[0], "L"), (right[0], "R"))):
        v = d_[col].astype(float)
        if v.notna().sum() == 0:
            continue
        lo, hi = min(0.0, v.min()), v.max()
        pad = (hi - lo) * 0.08 or 1.0
        hi, lo = hi + pad, lo - (pad if lo < 0 else 0)
        yy = lambda a, lo=lo, hi=hi: y0 + (a - lo) / (hi - lo) * ph  # noqa: E731
        if k == 0:
            for t in _ticks(lo, hi):
                d.add(
                    Line(x0, yy(t), x0 + pw, yy(t), strokeColor=_GRID, strokeWidth=0.5)
                )
        for t in _ticks(lo, hi):
            lab = f"{t:,.0f}" if hi - lo >= 10 else f"{t:,.1f}"
            d.add(
                String(
                    x0 - 4 if side == "L" else x0 + pw + 4,
                    yy(t) - 2.5,
                    lab,
                    fontName=F,
                    fontSize=6.3,
                    fillColor=_PAL[k],
                    textAnchor="end" if side == "L" else "start",
                )
            )
        pts = [(x, yy(a)) for x, a in zip(xs, v) if pd.notna(a)]
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            d.add(Line(xa, ya, xb, yb, strokeColor=_PAL[k], strokeWidth=1.7))
        for x, y in pts:
            d.add(Circle(x, y, 2, fillColor=_PAL[k], strokeColor=_PAL[k]))
    for x, lab in zip(xs, _years(d_)):
        d.add(
            String(
                x,
                y0 - 10,
                lab,
                fontName=F,
                fontSize=6.3,
                fillColor=colors.black,
                textAnchor="middle",
            )
        )
    d.add(
        Line(
            x0, y0, x0 + pw, y0, strokeColor=colors.HexColor("#999999"), strokeWidth=0.6
        )
    )
    return d


def chart_waterfall(
    steps: list[tuple[str, float | None]],
    total_label: str,
    title: str,
    w: float = 8.6,
    h: float = 6.0,
):
    """Cash-flow waterfall: each step floats from the running total; the last bar is the net total."""
    steps = [(a, 0.0 if b is None or pd.isna(b) else float(b)) for a, b in steps]
    if not steps or all(v == 0 for _, v in steps):
        return None
    d, W, H = _frame(w, h, title, [])
    run, bars = 0.0, []
    for lab, v in steps:
        bars.append((lab, run, run + v, GREEN if v >= 0 else RED, v))
        run += v
    bars.append((total_label, 0.0, run, NAVY, run))
    lo, hi = min(0.0, *[min(a, b) for _, a, b, _, _ in bars]), max(
        0.0, *[max(a, b) for _, a, b, _, _ in bars]
    )
    pad = (hi - lo) * 0.12 or 1.0
    lo, hi = lo - (pad if lo < 0 else 0), hi + pad
    x0, y0, pw, ph = 46, 22, W - 54, H - 46
    yy = lambda a: y0 + (a - lo) / (hi - lo) * ph  # noqa: E731
    for t in _ticks(lo, hi):
        d.add(Line(x0, yy(t), x0 + pw, yy(t), strokeColor=_GRID, strokeWidth=0.5))
        d.add(
            String(
                x0 - 4,
                yy(t) - 2.5,
                f"{t:,.0f}",
                fontName=F,
                fontSize=6.3,
                fillColor=GREY,
                textAnchor="end",
            )
        )
    bw = pw / len(bars)
    for i, (lab, a, b, colr, v) in enumerate(bars):
        x = x0 + i * bw + bw * 0.18
        d.add(
            Rect(
                x,
                yy(min(a, b)),
                bw * 0.64,
                max(abs(yy(b) - yy(a)), 0.8),
                fillColor=colr,
                strokeColor=None,
            )
        )
        d.add(
            String(
                x + bw * 0.32,
                yy(max(a, b)) + 3,
                f"{v:,.0f}",
                fontName=FB,
                fontSize=6.6,
                fillColor=colors.black,
                textAnchor="middle",
            )
        )
        d.add(
            String(
                x + bw * 0.32,
                y0 - 11,
                lab,
                fontName=F,
                fontSize=6.6,
                fillColor=colors.black,
                textAnchor="middle",
            )
        )
    d.add(
        Line(
            x0,
            yy(0),
            x0 + pw,
            yy(0),
            strokeColor=colors.HexColor("#666666"),
            strokeWidth=0.8,
        )
    )
    return d


def chart_hbar(
    labels: list[str],
    values: list[float],
    title: str,
    highlight: dict[str, str] | None = None,
    w: float = 17.4,
    h: float = 6.0,
):
    """Horizontal bar chart (first label on top)."""
    d, W, H = _frame(w, h, title, [])
    ch = HorizontalBarChart()
    ch.x, ch.y, ch.width, ch.height = 52, 8, W - 62, H - 30
    ch.data = [list(values[::-1])]
    ch.categoryAxis.categoryNames = labels[::-1]
    ch.categoryAxis.labels.fontName, ch.categoryAxis.labels.fontSize = F, 6
    lo, hi = _span(list(values))
    _axis(ch.valueAxis, lo, hi)
    ch.bars.strokeColor = None
    for i, lab in enumerate(labels[::-1]):
        ch.bars[(0, i)].fillColor = colors.HexColor(
            (highlight or {}).get(lab, "#2E86AB")
        )
    ch.barSpacing = 1.5
    d.add(ch)
    return d


def img(chart, width: float):
    """Scale a chart Drawing to `width`; a short note if there was nothing to draw."""
    if chart is None:
        return Paragraph(
            "Chart unavailable - no data in the source for this company.", SMALL
        )
    k = width / chart.width
    chart.scale(k, k)
    chart.width, chart.height = chart.width * k, chart.height * k
    return chart


# ------------------------------------------------------------------ building blocks
def tile_table(items: list[tuple[str, str]], cols: int = 3) -> Table:
    """Grid of KPI tiles (value over label); column widths sum to UW."""
    cells = [[Paragraph(clip(v), TILE_V), Paragraph(clip(k), TILE_L)] for k, v in items]
    rows = []
    for i in range(0, len(cells), cols):
        chunk = cells[i : i + cols] + [
            [Paragraph("", TILE_V), Paragraph("", TILE_L)]
        ] * (cols - len(cells[i : i + cols]))
        rows.append(
            [
                Table(
                    [[x[0]], [x[1]]],
                    colWidths=[UW / cols - 6],
                    style=[
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ],
                )
                for x in chunk
            ]
        )
    t = Table(rows, colWidths=[UW / cols] * cols)
    t.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#D1D5DB")),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D1D5DB")),
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return t


def data_table(
    header: list[str],
    rows: list[list[str]],
    widths: list[float],
    font: float = 7.2,
    zebra: bool = True,
    align_right_from: int = 2,
) -> Table:
    """Table with wrapped Paragraph cells; widths are scaled so they always sum to UW."""
    scale = UW / sum(widths)
    cs = ParagraphStyle("c", parent=CELL, fontSize=font, leading=font + 2)
    hs = ParagraphStyle("h", parent=cs, fontName=FB, textColor=colors.white)
    data = [[Paragraph(clip(h), hs) for h in header]] + [
        [Paragraph(clip(c), cs) for c in r] for r in rows
    ]
    t = Table(data, colWidths=[w * scale for w in widths], repeatRows=1)
    st = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#E5E7EB")),
    ]
    if zebra:
        st += [("BACKGROUND", (0, i), (-1, i), LIGHT) for i in range(2, len(data), 2)]
    t.setStyle(TableStyle(st))
    return t


def arrow(direction: str, good: bool = True, size: float = 12) -> Drawing:
    """Trend arrow drawn as a shape: up triangle, down triangle, or right-pointing triangle for flat. Green when the move is good, red when bad."""
    d = Drawing(size, size)
    col = GREY if direction == "flat" else (GREEN if good else RED)
    if direction == "up":
        d.add(Polygon([size / 2, size, 0, 0, size, 0], fillColor=col, strokeColor=col))
    elif direction == "down":
        d.add(
            Polygon([size / 2, 0, 0, size, size, size], fillColor=col, strokeColor=col)
        )
    else:
        d.add(Polygon([size, size / 2, 0, size, 0, 0], fillColor=col, strokeColor=col))
    return d


def trend_direction(series: pd.Series, years: int = 1, tol: float = 0.02) -> str:
    """'up' / 'down' / 'flat' from the change over the last `years` annual points (flat when within +-tol relative change)."""
    s = series.dropna()
    if len(s) <= years:
        return "flat"
    a, b = s.iloc[-1 - years], s.iloc[-1]
    if a == 0:
        return "flat"
    ch = (b - a) / abs(a)
    return "up" if ch > tol else "down" if ch < -tol else "flat"


def fit(flowables: list, height: float = FRAME_H) -> KeepInFrame:
    """Shrink a page's content to fit the frame, so a page can never overflow onto the next."""
    return KeepInFrame(UW, height, flowables, mode="shrink")


def page_decor(title: str):
    """onPage callback: thin header rule, footer text and page number."""

    def draw(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(NAVY)
        canvas.setLineWidth(1.2)
        canvas.line(MARGIN, PAGE_H - MARGIN + 6, PAGE_W - MARGIN, PAGE_H - MARGIN + 6)
        canvas.setFont(FB, 7.2)
        canvas.setFillColor(NAVY)
        canvas.drawString(MARGIN, PAGE_H - MARGIN + 10, "N100 FINANCIAL INTELLIGENCE")
        canvas.setFont(F, 7.2)
        canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - MARGIN + 10, title[:90])
        canvas.setFillColor(GREY)
        canvas.setFont(F, 6)
        canvas.drawString(MARGIN, MARGIN - 18, FOOTER)
        canvas.drawRightString(PAGE_W - MARGIN, MARGIN - 18, f"Page {doc.page}")
        canvas.restoreState()

    return draw
