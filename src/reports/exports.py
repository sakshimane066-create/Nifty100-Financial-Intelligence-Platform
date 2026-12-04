"""Excel exports (screener_output.xlsx, peer_comparison.xlsx) and radar PNGs - none of them need matplotlib.   python -m src.reports.exports"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.analytics.peer import PEER_METRICS, RADAR_METRICS, radar_normalised
from src.dashboard.utils.tables import _hex, rdylgn
from src.screener.engine import composite_score, load_config, load_universe, run_preset

ROOT = Path(__file__).resolve().parents[2]
HEAD = PatternFill("solid", fgColor="1F3864")
GOOD, MID, BAD = (
    PatternFill("solid", fgColor=c) for c in ("C6E0B4", "FFF2CC", "F8CBAD")
)
# column -> (label, good_threshold, bad_threshold, higher_is_better); None thresholds = no colouring
KPI_COLS = {
    "return_on_equity_pct": ("ROE %", 15, 8, True),
    "roce_pct": ("ROCE %", 15, 8, True),
    "net_profit_margin_pct": ("Net margin %", 10, 4, True),
    "operating_profit_margin_pct": ("OPM %", 15, 6, True),
    "debt_to_equity": ("D/E", 1, 2, False),
    "interest_coverage": ("Interest coverage", 5, 2, True),
    "free_cash_flow_cr": ("FCF (Rs Cr)", 0, None, True),
    "fcf_conversion_pct": ("FCF conversion %", 60, 30, True),
    "cfo_to_pat": ("CFO / PAT", 1, 0.5, True),
    "revenue_cagr_3y": ("Revenue CAGR 3Y %", 10, 3, True),
    "revenue_cagr_5y": ("Revenue CAGR 5Y %", 12, 4, True),
    "pat_cagr_3y": ("PAT CAGR 3Y %", 15, 3, True),
    "pat_cagr_5y": ("PAT CAGR 5Y %", 15, 3, True),
    "eps_cagr_5y": ("EPS CAGR 5Y %", 12, 3, True),
    "capex_intensity_pct": ("CapEx intensity %", 3, 8, False),
    "dividend_payout_ratio_pct": ("Dividend payout %", None, None, True),
    "earnings_per_share": ("EPS (Rs)", None, None, True),
    "book_value_per_share": ("BVPS (Rs)", None, None, True),
    "pe_ratio": ("P/E (sim.)", None, None, False),
    "pb_ratio": ("P/B (sim.)", None, None, False),
    "ev_ebitda": ("EV/EBITDA (sim.)", None, None, False),
    "dividend_yield_pct": ("Div. yield % (sim.)", None, None, True),
    "composite_quality_score": ("Quality score", 70, 40, True),
}


def _header(ws, labels: list[str], row: int = 1) -> None:
    for i, lab in enumerate(labels, start=1):
        c = ws.cell(row=row, column=i, value=lab)
        c.font, c.fill, c.alignment = (
            Font(bold=True, color="FFFFFF", name="Arial", size=9),
            HEAD,
            Alignment(horizontal="center", vertical="center", wrap_text=True),
        )
    ws.row_dimensions[row].height = 32


def _tone(v, good, bad, hib):
    if v is None or pd.isna(v) or good is None:
        return None
    if hib:
        return GOOD if v >= good else BAD if bad is not None and v < bad else MID
    return GOOD if v <= good else BAD if bad is not None and v > bad else MID


def screener_output(
    db: Path = ROOT / "data" / "nifty100.db",
    out: Path = ROOT / "output" / "screener_output.xlsx",
) -> dict:
    """One sheet per preset (rank, 4 id columns + 23 KPIs, colour-coded) plus a summary sheet."""
    cfg = load_config()
    with sqlite3.connect(db) as c:
        u = load_universe(c)
    u["composite_score"] = composite_score(u, cfg)
    wb = Workbook()
    summ = wb.active
    summ.title = "Summary"
    _header(
        summ, ["Preset", "Companies", "Expected (spec)", "Filters", "Ranked by", "Note"]
    )
    expected = {
        "Quality Compounder": "15-35",
        "Value Pick": "10-25",
        "Growth Accelerator": "8-20",
        "Dividend Champion": "10-20",
        "Debt-Free Blue Chip": "15-30",
        "Turnaround Watch": "5-15",
    }
    counts = {}
    for name, p in cfg["presets"].items():
        res = run_preset(u, name, cfg)
        counts[name] = len(res)
        note = (
            "P/E, P/B and dividend yield are from the SIMULATED market dataset."
            if any(k in p["filters"] for k in ("max_pe", "max_pb", "min_div_yield"))
            else ""
        )
        if name == "Value Pick":
            note += " Few companies pass because the simulated multiples are high."
        summ.append(
            [
                name,
                len(res),
                expected.get(name, ""),
                "; ".join(f"{k} {v}" for k, v in p["filters"].items())
                + (f"; {p['extra']}" if p.get("extra") else ""),
                p["rank_by"],
                note.strip(),
            ]
        )
        ws = wb.create_sheet(name[:31])
        cols = list(KPI_COLS)
        _header(
            ws,
            ["Rank", "Ticker", "Company", "Sector", "Composite score"]
            + [KPI_COLS[k][0] for k in cols],
        )
        for rank, (_, r) in enumerate(res.iterrows(), start=1):
            ws.append(
                [
                    rank,
                    r["company_id"],
                    r["company_name"],
                    r["broad_sector"],
                    round(float(r["composite_score"]), 1),
                ]
                + [None if pd.isna(r[k]) else round(float(r[k]), 2) for k in cols]
            )
            ws.cell(row=rank + 1, column=5).fill = (
                _tone(r["composite_score"], 60, 40, True) or MID
            )
            for j, k in enumerate(cols, start=6):
                t = _tone(r[k], *KPI_COLS[k][1:])
                if t:
                    ws.cell(row=rank + 1, column=j).fill = t
        ws.freeze_panes = "D2"
        ws.auto_filter.ref = ws.dimensions
        (
            ws.column_dimensions["A"].width,
            ws.column_dimensions["B"].width,
            ws.column_dimensions["C"].width,
            ws.column_dimensions["D"].width,
        ) = (6, 13, 36, 22)
        for j in range(5, 6 + len(cols)):
            ws.column_dimensions[get_column_letter(j)].width = 13
        ws.append([])
        ws.append(
            [
                "Colours: green = meets the benchmark, amber = in between, red = weak (thresholds from the KPI reference). Banks / NBFCs / insurers: ROCE, D/E and OPM are not meaningful."
            ]
        )
    for col, w in zip("ABCDEF", (22, 11, 14, 70, 22, 70)):
        summ.column_dimensions[col].width = w
    out.parent.mkdir(exist_ok=True)
    wb.save(out)
    return counts


def peer_comparison(
    db: Path = ROOT / "data" / "nifty100.db",
    out: Path = ROOT / "output" / "peer_comparison.xlsx",
) -> int:
    """One sheet per peer group: 10 metric values + 10 percentile ranks (20 metrics), colour-coded, plus flags."""
    with sqlite3.connect(db) as c:
        groups = pd.read_sql("SELECT * FROM peer_groups", c)
        pp = pd.read_sql(
            "SELECT * FROM peer_percentiles WHERE fy = (SELECT MAX(fy) FROM peer_percentiles)",
            c,
        )
        names = pd.read_sql("SELECT id, company_name FROM companies", c).set_index(
            "id"
        )["company_name"]
        flags = pd.read_sql(
            "SELECT company_id, peer_group, best_in_class, watch_list FROM peer_flags WHERE fy = (SELECT MAX(fy) FROM peer_flags)",
            c,
        )
    fy = int(pp["fy"].max())
    wb = Workbook()
    wb.remove(wb.active)
    for g in sorted(groups["peer_group_name"].unique()):
        ws = wb.create_sheet(g[:31])
        mem = groups[groups["peer_group_name"] == g]
        sub = pp[pp["peer_group"] == g]
        vals = sub.pivot(index="company_id", columns="metric", values="value").reindex(
            columns=list(PEER_METRICS)
        )
        pct = sub.pivot(
            index="company_id", columns="metric", values="percentile_rank"
        ).reindex(columns=list(PEER_METRICS))
        labs = [PEER_METRICS[m][0] for m in PEER_METRICS]
        _header(
            ws,
            ["Ticker", "Company", "Benchmark"]
            + [f"{x} (value)" for x in labs]
            + [f"{x} (pctl 0-100)" for x in labs]
            + ["Best in class", "Watch list"],
        )
        for r, (_, m) in enumerate(
            mem.sort_values("is_benchmark", ascending=False).iterrows(), start=2
        ):
            t = m["company_id"]
            f = flags[(flags["company_id"] == t) & (flags["peer_group"] == g)]
            row = (
                [t, names.get(t, ""), "Yes" if m["is_benchmark"] else ""]
                + [
                    (
                        None
                        if t not in vals.index or pd.isna(vals.loc[t, k])
                        else round(float(vals.loc[t, k]), 2)
                    )
                    for k in PEER_METRICS
                ]
                + [
                    (
                        None
                        if t not in pct.index or pd.isna(pct.loc[t, k])
                        else round(float(pct.loc[t, k]) * 100)
                    )
                    for k in PEER_METRICS
                ]
                + [
                    "Yes" if len(f) and f["best_in_class"].iloc[0] else "",
                    "Yes" if len(f) and f["watch_list"].iloc[0] else "",
                ]
            )
            ws.append(row)
            for j in range(14, 24):
                v = row[j - 1]
                if v is not None:
                    ws.cell(row=r, column=j).fill = PatternFill(
                        "solid", fgColor=_hex(rdylgn(v / 100))[1:]
                    )
        ws.freeze_panes = "D2"
        ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 13, 34
        for j in range(3, 26):
            ws.column_dimensions[get_column_letter(j)].width = 12
        ws.append([])
        ws.append(
            [
                f"FY{fy}. Percentiles are within the group (100 = best; D/E is inverted). Companies without data for a metric are left blank."
            ]
        )
    out.parent.mkdir(exist_ok=True)
    wb.save(out)
    return len(wb.sheetnames)


# ---------------------------------------------------------------- radar PNGs (Pillow)
def _font(size: int):
    from PIL import ImageFont

    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def radar_png(
    path: Path,
    title: str,
    subtitle: str,
    labels: list[str],
    company: list[float],
    avg: list[float],
    name: str,
    size: int = 720,
) -> None:
    """8-axis radar: company (navy) over the peer average (orange), 0-100 scale."""
    from PIL import Image, ImageDraw

    n, cx, cy, R = len(labels), size // 2, size // 2 + 10, size * 0.30
    ang = [-np.pi / 2 + 2 * np.pi * i / n for i in range(n)]
    pt = lambda v, i: (
        cx + R * v / 100 * np.cos(ang[i]),
        cy + R * v / 100 * np.sin(ang[i]),
    )  # noqa: E731
    base = Image.new("RGBA", (size, size), "white")
    d = ImageDraw.Draw(base)
    for ring in (25, 50, 75, 100):
        d.polygon([pt(ring, i) for i in range(n)], outline="#C8CDD3")
        d.text(
            (cx + 3, cy - R * ring / 100 - 12),
            str(ring),
            fill="#8A929C",
            font=_font(11),
        )
    for i in range(n):
        d.line([(cx, cy), pt(100, i)], fill="#C8CDD3")
        lx, ly = pt(118, i)
        w = d.textlength(labels[i], font=_font(15))
        d.text((lx - w / 2, ly - 8), labels[i], fill="#1F3864", font=_font(15))
    layer = Image.new("RGBA", (size, size), (255, 255, 255, 0))
    ld = ImageDraw.Draw(layer)
    for vals, fill, line in (
        (avg, (244, 162, 97, 90), "#E07A1F"),
        (company, (31, 56, 100, 110), "#1F3864"),
    ):
        pts = [pt(max(v, 0), i) for i, v in enumerate(vals)]
        ld.polygon(pts, fill=fill)
        ld.line(pts + [pts[0]], fill=line, width=3)
        for p in pts:
            ld.ellipse([p[0] - 4, p[1] - 4, p[0] + 4, p[1] + 4], fill=line)
    out = Image.alpha_composite(base, layer).convert("RGB")
    d = ImageDraw.Draw(out)
    d.text((24, 16), title, fill="#1F3864", font=_font(22))
    d.text((24, 46), subtitle, fill="#6B7280", font=_font(13))
    d.rectangle([24, size - 40, 40, size - 26], fill="#1F3864")
    d.text((46, size - 42), name, fill="black", font=_font(14))
    d.rectangle([size // 2 - 20, size - 40, size // 2 - 4, size - 26], fill="#E07A1F")
    d.text((size // 2, size - 42), "Peer group average", fill="black", font=_font(14))
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path, optimize=True)


def radar_charts(
    db: Path = ROOT / "data" / "nifty100.db",
    out_dir: Path = ROOT / "reports" / "radar_charts",
) -> int:
    """One radar PNG per company vs its peer group (or, if it has none, its sector) at the latest year."""
    with sqlite3.connect(db) as c:
        r = pd.read_sql(
            "SELECT r.*, s.broad_sector, co.company_name FROM financial_ratios r JOIN sectors s ON s.company_id = r.company_id "
            "JOIN companies co ON co.id = r.company_id WHERE r.is_latest = 1",
            c,
        ).set_index("company_id")
        groups = pd.read_sql("SELECT peer_group_name g, company_id FROM peer_groups", c)
    labels = [PEER_METRICS[m][0] for m in RADAR_METRICS]
    made = 0
    for t in r.index:
        mine = groups[groups["company_id"] == t]
        if len(mine):
            g = mine["g"].iloc[0]
            members, basis = (
                groups.loc[groups["g"] == g, "company_id"],
                f"Peer group: {g}",
            )
        else:
            members, basis = (
                r.index[r["broad_sector"] == r.loc[t, "broad_sector"]].to_series(),
                f"Sector peers: {r.loc[t, 'broad_sector']} (no peer group defined)",
            )
        vals = r.loc[r.index.intersection(members), RADAR_METRICS].astype(float)
        norm = radar_normalised(vals)
        fin = (
            " | financial company: ROCE and D/E not meaningful"
            if r.loc[t, "is_financial"]
            else ""
        )
        radar_png(
            out_dir / f"{t.replace('&', '_').replace('/', '_')}_radar.png",
            f"{r.loc[t, 'company_name']}"[:46],
            f"{basis} | FY{int(r.loc[t, 'fy'])}{fin}",
            labels,
            norm.loc[t].fillna(0).tolist(),
            norm.mean().fillna(0).tolist(),
            t,
        )
        made += 1
    return made


def build_exports() -> dict:
    """All three Sprint 3 deliverables."""
    return {
        "screener_presets": screener_output(),
        "peer_sheets": peer_comparison(),
        "radar_pngs": radar_charts(),
    }


if __name__ == "__main__":
    print(build_exports())
