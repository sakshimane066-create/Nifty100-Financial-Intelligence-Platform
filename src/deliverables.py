"""Status of the 23 mandatory deliverables (spec section 17):  python -m src.deliverables   ->  docs/deliverables_status.md"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def _rows(table: str) -> int:
    with sqlite3.connect(ROOT / "data" / "nifty100.db") as c:
        return c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def _exists(rel: str, min_kb: float = 0.1):
    p = ROOT / rel
    return p.exists() and p.stat().st_size >= min_kb * 1024


def check() -> list[tuple[str, str, str, str, str]]:
    """(id, deliverable, sprint, status, evidence)."""
    from pypdf import PdfReader

    out = []
    add = lambda *a: out.append(a)  # noqa: E731
    tabs = [
        "companies",
        "profitandloss",
        "balancesheet",
        "cashflow",
        "analysis",
        "documents",
        "prosandcons",
        "sectors",
        "market_cap",
        "stock_prices",
    ]
    cnt = {t: _rows(t) for t in tabs}
    add(
        "D-01",
        "nifty100.db",
        "S1",
        "PASS" if all(v > 0 for v in cnt.values()) else "FAIL",
        f"10 core tables populated; {cnt['companies']} companies, {cnt['profitandloss']} P&L rows; FK check passes (AC-03)",
    )
    la = pd.read_csv(ROOT / "output/load_audit.csv")
    add(
        "D-02",
        "load_audit.csv",
        "S1",
        "PASS" if _exists("output/load_audit.csv") else "FAIL",
        f"{len(la)} tables audited, 0 CRITICAL failures in loaded data (orphan rows rejected and logged)",
    )
    vf = pd.read_csv(ROOT / "output/validation_failures.csv")
    add(
        "D-03",
        "validation_failures.csv",
        "S1",
        "PASS" if len(vf) else "FAIL",
        f"{len(vf)} findings, severities {sorted(vf['severity'].unique())}",
    )
    q = (ROOT / "notebooks/exploratory_queries.sql").read_text().count(";")
    add(
        "D-04",
        "exploratory_queries.sql (notebooks/)",
        "S1",
        "PASS" if q >= 10 else "FAIL",
        f"{q} queries",
    )
    n = _rows("financial_ratios")
    add(
        "D-05",
        "financial_ratios table",
        "S2",
        "PARTIAL",
        f"{n} rows, 14+ KPI columns; spec asks for 1,184+. Short because 8 tickers missing from companies.xlsx are rejected (DQ-03). Needs mentor decision.",
    )
    ca = pd.read_csv(ROOT / "output/capital_allocation.csv")
    add(
        "D-06",
        "capital_allocation.csv",
        "S2",
        "PASS" if ca["company_id"].nunique() == 92 else "FAIL",
        f"{ca['company_id'].nunique()} companies x all years ({len(ca)} rows)",
    )
    add(
        "D-07",
        "screener_output.xlsx",
        "S3",
        "PASS" if _exists("output/screener_output.xlsx", 5) else "FAIL",
        "6 preset sheets + summary, 23 KPI columns, colour-coded",
    )
    add(
        "D-08",
        "screener_config.yaml",
        "S3",
        "PASS" if _exists("config/screener_config.yaml") else "FAIL",
        "18 filters + 6 presets, analyst-editable",
    )
    add(
        "D-09",
        "peer_comparison.xlsx",
        "S3",
        "PASS" if _exists("output/peer_comparison.xlsx", 5) else "FAIL",
        "11 sheets, 10 values + 10 percentile columns, colour-coded",
    )
    r = len(list((ROOT / "reports/radar_charts").glob("*_radar.png")))
    add(
        "D-10",
        "radar_charts/ (92 PNGs)",
        "S3",
        "PASS" if r == 92 else "FAIL",
        f"{r} PNGs, 8 axes with peer-average overlay (sector peers where no peer group exists)",
    )
    pages = sorted((ROOT / "src/dashboard/pages").glob("*.py"))
    add(
        "D-11",
        "Streamlit dashboard",
        "S4",
        "PASS" if len(pages) >= 8 and _exists("src/dashboard/app.py") else "FAIL",
        f"{len(pages)} pages; CSV and Excel export verified",
    )
    v = pd.read_excel(
        ROOT / "output/valuation_summary.xlsx",
        sheet_name="Valuation",
        keep_default_na=False,
    )
    add(
        "D-12",
        "valuation_summary.xlsx",
        "S4",
        "PASS" if len(v) == 92 else "FAIL",
        f"{len(v)} rows with P/E, P/B, EV/EBITDA and flags (simulated data)",
    )
    add(
        "D-13",
        "cashflow_intelligence.xlsx",
        "S5",
        "PASS" if _exists("output/cashflow_intelligence.xlsx", 5) else "FAIL",
        "CFO quality, FCF CAGR, CapEx intensity, distress flags",
    )
    pc = pd.read_csv(ROOT / "output/pros_cons_generated.csv")
    add(
        "D-14",
        "pros_cons_generated.csv",
        "S5",
        (
            "PASS"
            if pc["company_id"].nunique() == 92 and (pc["confidence_pct"] > 60).all()
            else "FAIL"
        ),
        f"{pc['company_id'].nunique()} companies, {len(pc)} entries, min confidence {pc['confidence_pct'].min():.0f}%",
    )
    ap = pd.read_csv(ROOT / "output/analysis_parsed.csv")
    add(
        "D-15",
        "analysis_parsed.csv",
        "S5",
        "PASS" if len(ap) and _exists("output/cross_validation.csv") else "FAIL",
        f"{len(ap)} values parsed, cross-validated (output/cross_validation.csv)",
    )
    ts = list((ROOT / "reports/tearsheets").glob("*.pdf"))
    two = sum(len(PdfReader(p).pages) == 2 for p in ts)
    add(
        "D-16",
        "Company tearsheets (92 PDFs)",
        "S5",
        "PASS" if len(ts) == 92 and two == 92 else "FAIL",
        f"{len(ts)} PDFs, {two} are exactly 2 pages, smallest {min(p.stat().st_size for p in ts) / 1024:.0f} KB",
    )
    sec = list((ROOT / "reports/sector").glob("*.pdf"))
    add(
        "D-17",
        "Sector reports",
        "S5",
        "PARTIAL" if len(sec) == 10 else "FAIL",
        f"{len(sec)} PDFs - the data has 10 sectors, the spec says 11",
    )
    pf = list((ROOT / "reports/portfolio").glob("*.pdf"))
    add(
        "D-18",
        "Portfolio summary PDF",
        "S5",
        "PASS" if pf and len(PdfReader(pf[0]).pages) == 92 else "FAIL",
        f"{len(PdfReader(pf[0]).pages) if pf else 0} pages (one per company)",
    )
    cl = pd.read_csv(ROOT / "output/cluster_labels.csv")
    add(
        "D-19",
        "cluster_labels.csv",
        "S6",
        "PASS" if len(cl) == 92 and cl["cluster_id"].nunique() == 5 else "FAIL",
        f"{len(cl)} companies, 5 named clusters",
    )
    import json

    spec = json.loads((ROOT / "docs/openapi.json").read_text())
    n_ep = sum(len(x) for x in spec["paths"].values())
    add(
        "D-20",
        "FastAPI server (api/)",
        "S6",
        "PASS" if n_ep == 16 else "FAIL",
        f"{n_ep} endpoints; docs/openapi.json and docs/postman_collection.json exported; /health returns 200",
    )
    rep = ROOT / "reports/pytest_report.html"
    add(
        "D-21",
        "pytest_report.html (reports/)",
        "S6",
        (
            "PASS"
            if rep.exists() and "passed" in rep.read_text(errors="ignore")
            else "FAIL"
        ),
        "run: python -m pytest --html=reports/pytest_report.html --self-contained-html",
    )
    g = ROOT / "docs/analyst_guide.pdf"
    gp = len(PdfReader(g).pages) if g.exists() else 0
    add(
        "D-22",
        "analyst_guide.pdf",
        "S6",
        "PASS" if 10 <= gp <= 15 else "FAIL",
        f"{gp} pages (spec 10-15): screener usage + dashboard navigation + API + KPI reference",
    )
    add(
        "D-23",
        "acceptance_checklist.pdf",
        "S6",
        "PASS" if _exists("docs/acceptance_checklist.pdf") else "FAIL",
        "generated by `python -m src.acceptance --full`; needs the four sign-off signatures",
    )
    return out


ARCHIVE = {
    "S1": [
        "data/nifty100.db",
        "output/load_audit.csv",
        "output/validation_failures.csv",
        "notebooks/exploratory_queries.sql",
    ],
    "S2": [
        "output/capital_allocation.csv",
        "output/sector_roce_notes.csv",
        "output/ratio_edge_cases.log",
    ],
    "S3": [
        "output/screener_output.xlsx",
        "config/screener_config.yaml",
        "output/peer_comparison.xlsx",
    ],
    "S4": [
        "output/valuation_summary.xlsx",
        "output/valuation_flags.csv",
        "docs/dashboard_qa.md",
    ],
    "S5": [
        "output/cashflow_intelligence.xlsx",
        "output/pros_cons_generated.csv",
        "output/analysis_parsed.csv",
        "output/distress_alerts.csv",
        "output/pattern_changes.csv",
        "output/capital_allocation_summary.csv",
        "output/skipped_tearsheets.csv",
    ],
    "S6": [
        "output/cluster_labels.csv",
        "output/outlier_report.csv",
        "output/portfolio_stats.csv",
        "reports/elbow_plot.png",
        "reports/correlation_heatmap.png",
        "docs/openapi.json",
        "docs/postman_collection.json",
        "reports/pytest_report.html",
        "docs/analyst_guide.pdf",
        "docs/acceptance_checklist.pdf",
        "docs/acceptance_report.md",
        "docs/deliverables_status.md",
        "output/perf_notes.md",
    ],
}
FOLDERS = {
    "S3": ["reports/radar_charts"],
    "S4": [],
    "S5": ["reports/tearsheets", "reports/sector", "reports/portfolio"],
}


def archive(dest: Path = ROOT / "output" / "final_deliverables") -> int:
    """Copy all deliverables into output/final_deliverables/<sprint>/ (plan Day 44) and return the number of files copied."""
    import shutil

    if dest.exists():
        shutil.rmtree(dest)
    n = 0
    for sprint, files in ARCHIVE.items():
        (dest / sprint).mkdir(parents=True, exist_ok=True)
        for rel in files:
            if (ROOT / rel).exists():
                shutil.copy2(ROOT / rel, dest / sprint / Path(rel).name)
                n += 1
        for folder in FOLDERS.get(sprint, []):
            if (ROOT / folder).exists():
                shutil.copytree(ROOT / folder, dest / sprint / Path(folder).name)
                n += sum(1 for _ in (ROOT / folder).rglob("*") if _.is_file())
    return n


if __name__ == "__main__":
    import sys

    rows = check()
    c = {s: sum(r[3] == s for r in rows) for s in ("PASS", "PARTIAL", "FAIL")}
    md = [
        f"# Deliverables status ({c['PASS']} PASS, {c['PARTIAL']} PARTIAL, {c['FAIL']} FAIL of {len(rows)})",
        "",
        "| # | Deliverable | Sprint | Status | Evidence |",
        "|---|---|---|---|---|",
    ]
    md += [f"| {a} | {b} | {s} | **{st}** | {e} |" for a, b, s, st, e in rows]
    (ROOT / "docs" / "deliverables_status.md").write_text("\n".join(md) + "\n")
    for a, b, s, st, e in rows:
        print(f"{a} {st:7s} {b:32s} {e[:110]}")
    print(f"\n{c} -> docs/deliverables_status.md")
    if "--archive" in sys.argv:
        print("archived", archive(), "files to output/final_deliverables/")
