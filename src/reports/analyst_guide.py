"""Analyst guide PDF (deliverable D-22): screener usage + dashboard navigation + KPI reference + API quick start.  python -m src.reports.analyst_guide"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import yaml
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

from src.reports import common as c
from src.reports.common import BODY, H1, H2, SMALL, ROOT

B = lambda t: Paragraph(t, BODY)  # noqa: E731
BUL = lambda items: [Paragraph("&bull; " + i, BODY) for i in items]  # noqa: E731
T = lambda h, r, w: c.data_table(h, r, w, font=8)  # noqa: E731


def sections() -> list[list]:
    """Each element is the flowables of one section (a section starts on a new page)."""
    cfg = yaml.safe_load((ROOT / "config" / "screener_config.yaml").read_text())
    S: list[list] = []
    S.append(
        [
            Paragraph("N100 Financial Intelligence Platform", c.H1),
            Paragraph("Analyst guide: screener, dashboard, API and reports", c.H2),
            Paragraph(
                f"Version 1.0 | {date.today():%d %B %Y} | Confidential - internal use only",
                SMALL,
            ),
            Spacer(1, 10),
            B(
                "This guide shows an analyst how to use the platform day to day: rebuild the data, open the dashboard, screen the 92 Nifty 100 companies, read the "
                "KPIs and scores correctly, pull data through the REST API and find the generated reports. It also lists the known data limitations, which you should "
                "read before quoting any number."
            ),
            Paragraph("What the platform contains", c.H2),
            T(
                ["Layer", "What it does", "Where"],
                [
                    [
                        "ETL",
                        "Loads 12 Excel files, normalises tickers and fiscal years, applies 19 data-quality rules, writes SQLite",
                        "src/etl, data/nifty100.db",
                    ],
                    [
                        "Ratio engine",
                        "50+ KPI columns per company-year: margins, returns, leverage, CAGR, cash-flow quality, capital-allocation pattern",
                        "src/analytics/ratios.py",
                    ],
                    [
                        "Screener",
                        "18 configurable filters, 6 preset screens, composite score 0-100",
                        "src/screener, config/screener_config.yaml",
                    ],
                    [
                        "Peers and sectors",
                        "Percentile ranks in 11 peer groups, sector medians, KMeans clusters",
                        "src/analytics",
                    ],
                    [
                        "Intelligence",
                        "Rule-based pros/cons, cash-flow intelligence, valuation flags (simulated data)",
                        "src/nlp, src/analytics",
                    ],
                    [
                        "Reports",
                        "92 tearsheets, 10 sector reports, portfolio summary, Excel exports",
                        "reports/, output/",
                    ],
                    [
                        "Dashboard and API",
                        "10-page Streamlit app and a 16-endpoint FastAPI service",
                        "src/dashboard, src/api",
                    ],
                ],
                [3, 9.5, 5],
            ),
        ]
    )
    S.append(
        [
            Paragraph("1. Getting started", H1),
            B(
                "Python 3.10 or newer. In the project folder run the commands below. The ETL step deletes and rebuilds the database, so always run the whole pipeline, not single steps."
            ),
            T(
                ["Task", "Command"],
                [
                    ["Install packages", "pip install -r requirements.txt"],
                    ["Rebuild everything (about 10 seconds)", "python -m src.pipeline"],
                    [
                        "Also regenerate PDF reports (1-2 minutes)",
                        "python -m src.pipeline --reports",
                    ],
                    ["Run the tests", "python -m pytest"],
                    [
                        "Open the dashboard",
                        "streamlit run src/dashboard/app.py   (http://localhost:8501)",
                    ],
                    [
                        "Start the API",
                        "uvicorn src.api.main:app --port 8000   (docs at http://localhost:8000/docs)",
                    ],
                    [
                        "Check the 20 acceptance gates",
                        "python -m src.acceptance --full",
                    ],
                ],
                [6, 11.5],
            ),
            Paragraph("Troubleshooting", H2),
            *BUL(
                [
                    "<b>'no such table' errors:</b> the database was rebuilt partly. Run <b>python -m src.pipeline</b> and restart the app.",
                    "<b>matplotlib DLL blocked (Windows Application Control):</b> matplotlib is optional. Nothing needs fixing; PDF reports use built-in charts.",
                    "<b>Port already in use:</b> another Streamlit window is open on 8501 - Streamlit starts on 8502; close the old window.",
                    "<b>Logos missing:</b> logos use website favicons and need internet; a coloured ticker badge is shown offline.",
                    "<b>Old numbers after a rebuild:</b> restart the dashboard (query results are cached for 10 minutes).",
                ]
            ),
        ]
    )
    S.append(
        [
            Paragraph("2. Data, quality rules and known limitations", H1),
            B(
                "Core data comes from Screener.in / BSE filings (7 files). Stock prices, market cap and the valuation multiples are <b>simulated</b> and are labelled so everywhere. "
                "Every rule violation is written to <b>output/validation_failures.csv</b> with company, year, field, issue and severity."
            ),
            T(
                ["Rule", "What it checks", "Typical action"],
                [
                    [
                        "DQ-01..03",
                        "Unique tickers, unique (company, year), every child row has a company",
                        "Reject / keep last; log",
                    ],
                    ["DQ-04, 15", "Balance sheet balances (1% / strict)", "Flag only"],
                    [
                        "DQ-05",
                        "Source OPM matches operating profit / sales",
                        "Ratio engine uses the computed OPM",
                    ],
                    [
                        "DQ-06..12, 14",
                        "Sales positive, year and ticker format, net-cash identity, fixed assets, tax and payout ranges, EPS sign",
                        "Flag or coerce",
                    ],
                    [
                        "DQ-13",
                        "Annual-report URL returns 200 (opt-in network check)",
                        "Log",
                    ],
                    [
                        "DQ-16",
                        "At least 5 years of history",
                        "Exclude from CAGR if under 3 years",
                    ],
                    [
                        "DQ-17 (added)",
                        "Sales / total assets over 8: balance sheet on a different scale than the P&L (BEL, HAL, INDIGO, LT)",
                        "Balance-sheet ratios set to blank",
                    ],
                    [
                        "DQ-18 (added)",
                        "operating_profit and opm_percentage swapped (9 companies, 107 rows)",
                        "Columns swapped back",
                    ],
                    [
                        "DQ-19 (added)",
                        "Documented override applied (LT description, ABB sector)",
                        "config/company_overrides.yaml",
                    ],
                ],
                [2.6, 10.4, 4.5],
            ),
            Paragraph("Limitations to remember", H2),
            *BUL(
                [
                    "<b>92 companies:</b> 8 tickers (WIPRO, VEDL, ZOMATO, ULTRACEMCO, UNIONBANK, UNITDSPR, VBL, ZYDUSLIFE) appear in the financial files but not in companies.xlsx and are rejected.",
                    "<b>SBIN has no balance sheet</b> in the source; its ROE, ROCE and D/E are blank.",
                    "<b>Banks, NBFCs and insurers:</b> ROCE, D/E, operating margin and interest coverage are not meaningful (deposits and float behave like debt; loan flows sit in operating cash flow). They are shown as n/m or skipped.",
                    "<b>Simulated market data:</b> P/E, P/B, EV/EBITDA, market cap, dividend yield and FCF yield are for demonstrating the method only.",
                    "<b>CapEx and FCF are proxies:</b> CapEx = |investing cash flow| and FCF = CFO + CFI, per the specification.",
                ]
            ),
        ]
    )
    S.append(
        [
            Paragraph("3. Dashboard navigation", H1),
            B(
                "Start the app and use the sidebar to switch pages. Company-specific pages (Profile, Trends, Annual Reports) share the company you picked last."
            ),
            T(
                ["Page", "Use it to", "Tips"],
                [
                    [
                        "Home",
                        "See the universe at a glance: average ROE, median P/E (simulated) and D/E, company count, median revenue CAGR, debt-free count, sector donut, top-5 quality scores",
                        "Fiscal-year selector 2019-2024 and a sector filter in the sidebar; all tiles update",
                    ],
                    [
                        "Company Profile",
                        "One company in depth: card with logo, six KPI tiles, revenue / profit, ROE-ROCE, liabilities and cash-flow charts, rule-based pros and cons",
                        "Search by name or ticker; ?ticker=TCS in the URL deep-links; download the tearsheet PDF",
                    ],
                    [
                        "Screener",
                        "Filter the universe (next section)",
                        "Presets fill the sliders; CSV and Excel download",
                    ],
                    [
                        "Peers",
                        "Compare a company with its peer group",
                        "Radar vs peer average and benchmark; KPI table highlights the benchmark",
                    ],
                    [
                        "Trends",
                        "Plot up to 3 metrics over time",
                        "Labels on each point are year-on-year % change",
                    ],
                    [
                        "Sectors",
                        "Revenue vs ROE bubble chart and sector medians",
                        "Bubble size is simulated market cap; colour is sub-sector",
                    ],
                    [
                        "Capital Allocation",
                        "Treemap of cash-flow patterns",
                        "Pick a pattern to list its companies",
                    ],
                    [
                        "Annual Reports",
                        "Open BSE annual-report PDFs by year",
                        "Tick 'Verify links' to find 404s (red badge)",
                    ],
                    [
                        "Valuation",
                        "Caution / Discount / Fair flags and P/E trends",
                        "SIMULATED data - method demonstration only",
                    ],
                    [
                        "Cash Flow",
                        "Earnings quality, CapEx intensity, FCF conversion, distress",
                        "Filter by sector or distress only",
                    ],
                ],
                [3, 8.5, 6],
            ),
        ]
    )
    pre = [
        [n, "; ".join(f"{k} {v}" for k, v in p["filters"].items()), p["rank_by"]]
        for n, p in cfg["presets"].items()
    ]
    S.append(
        [
            Paragraph("4. Screener guide", H1),
            B(
                "The Screener page has 10 sliders. A slider left at its starting value is switched off, so a fresh page shows all 92 companies. Move a slider to apply that filter; results update live and "
                "are ranked by composite score. Click a preset button to fill the sliders, then adjust any of them to refine."
            ),
            Paragraph(
                "The six presets (edit config/screener_config.yaml to change them)", H2
            ),
            T(["Preset", "Filters", "Ranked by"], pre, [3.6, 10.2, 3.7]),
            Paragraph("Sliders and what they mean", H2),
            T(
                ["Slider", "Meaning"],
                [
                    ["Min ROE %", "Net profit / (equity + reserves)"],
                    [
                        "Max D/E",
                        "Borrowings / equity; ignored for banks, NBFCs and insurers",
                    ],
                    ["Min FCF (Rs Cr)", "Operating + investing cash flow, latest year"],
                    [
                        "Min revenue / PAT CAGR 5Y",
                        "Compound growth; blank (turnaround, loss) fails the filter",
                    ],
                    ["Min OPM %", "Operating profit / sales; ignored for financials"],
                    [
                        "Max P/E, P/B, min dividend yield",
                        "From the simulated market dataset",
                    ],
                    [
                        "Min interest coverage",
                        "(Operating profit + other income) / interest; debt-free companies pass",
                    ],
                ],
                [5.5, 12],
            ),
            Paragraph("Composite score (0-100)", H2),
            B(
                "Profitability 35% (ROE 15, ROCE 10, net margin 10) + Cash quality 30% (FCF CAGR 15, CFO/PAT 10, positive FCF 5) + Growth 20% (revenue and PAT CAGR) + Leverage 15% (D/E 10, interest coverage 5). "
                "Each metric is capped at the 10th and 90th percentile and scaled 0-100. An undefined CAGR scores 0; financials get a neutral leverage score of 50."
            ),
        ]
    )
    S.append(
        [
            Paragraph("5. Reading the numbers", H1),
            T(
                ["KPI", "Formula", "Good", "Watch out"],
                [
                    [
                        "ROE",
                        "Net profit / (equity + reserves)",
                        "> 15%; > 20% excellent",
                        "Blank when equity is not positive",
                    ],
                    [
                        "ROCE",
                        "EBIT / (equity + reserves + borrowings)",
                        "> 15%; > 25% excellent",
                        "Not meaningful for financials",
                    ],
                    [
                        "Net / operating margin",
                        "Net profit or operating profit / sales",
                        "> 10% / > 15%",
                        "Operating margin n/m for banks",
                    ],
                    [
                        "Debt / equity",
                        "Borrowings / (equity + reserves)",
                        "< 1; < 0.5 conservative",
                        "Structurally high for banks",
                    ],
                    [
                        "Interest coverage",
                        "(Op. profit + other income) / interest",
                        "> 3 safe; > 5 strong",
                        "'Debt free' when interest is 0",
                    ],
                    [
                        "Revenue / PAT CAGR",
                        "(end / start)^(1/n) - 1",
                        "> 10% / > 15% (5Y)",
                        "Turnaround and loss cases show blank",
                    ],
                    [
                        "Free cash flow",
                        "CFO + CFI",
                        "Positive",
                        "Three negative years in a row raises a flag",
                    ],
                    [
                        "CFO / PAT (5Y)",
                        "Cumulative CFO / cumulative PAT",
                        "> 1.0 high quality",
                        "< 0.5 accrual risk",
                    ],
                    [
                        "CapEx intensity",
                        "|CFI| / sales",
                        "< 3% light, > 8% heavy",
                        "Proxy; includes non-CapEx investing",
                    ],
                    [
                        "FCF conversion",
                        "FCF / operating profit",
                        "> 60% efficient",
                        "< 30% CapEx heavy",
                    ],
                    [
                        "Quality score",
                        "0.30 ROE + 0.25 FCF conv. + 0.25 ROCE + 0.20 D/E, scaled 0-100",
                        "70+ excellent",
                        "Needs 3 of 4 inputs",
                    ],
                ],
                [3.1, 6.1, 4.2, 4.1],
            ),
            Paragraph("Capital-allocation patterns", H2),
            T(
                ["Pattern (CFO, CFI, CFF)", "Meaning"],
                [
                    [
                        "Reinvestor / Shareholder Returns (+ - -)",
                        "Funds growth and repays debt from operations; split by dividend payout of 40% or more",
                    ],
                    [
                        "Growth Investor (+ - +)",
                        "Invests more than operations produce, using external funding",
                    ],
                    [
                        "Harvester (+ + -)",
                        "Selling investments while repaying debt or paying out",
                    ],
                    ["Cash Accumulator (+ + +)", "Cash building from every source"],
                    [
                        "Distress Signal (CFO negative, CFF positive)",
                        "Operations funded by financing: a red flag for non-financials",
                    ],
                    [
                        "Lending Growth (Financials)",
                        "Negative CFO is normal for lenders (loan growth sits in operating cash flow)",
                    ],
                ],
                [6.5, 11],
            ),
        ]
    )
    S.append(
        [
            Paragraph("6. Peers, clusters and valuation flags", H1),
            B(
                "<b>Peer percentiles:</b> within a group, each company is ranked 0-1 on 10 metrics (1 is best; D/E is inverted). <b>Best in Class</b> means 75th percentile or better on at least 6 of 10 metrics; "
                "<b>Watch List</b> means 25th percentile or worse on at least 4. Only 55 companies belong to a peer group; the others show 'No peer group assigned'."
            ),
            B(
                "<b>Clusters:</b> KMeans with 5 clusters on ROE, D/E, revenue CAGR, FCF CAGR and operating margin (missing values filled with the sector median, extremes capped at the 5th/95th percentile, then standardised). "
                "Cluster names describe the centroid and are heuristics, not official categories. Files: output/cluster_labels.csv, cluster_profile.csv, outlier_report.csv, portfolio_stats.csv; reports/elbow_plot.png, reports/correlation_heatmap.png."
            ),
            B(
                "<b>Valuation flags (simulated data):</b> Caution if P/E is over 1.5x its sector median, Discount if under 0.7x, otherwise Fair. Sectors with fewer than 4 companies get N/A because a median of two or three "
                "companies is not a benchmark."
            ),
            Paragraph("Rule-based pros and cons", H2),
            B(
                "Twelve pro rules and twelve con rules turn KPI thresholds into sentences (for example ROE over 20% sustained, debt-free, FCF positive five years, high leverage, negative FCF three years). Each entry has a "
                "confidence between 61 and 95%. If no rule fires, a sector-relative statement is used. These are screening aids, not investment advice."
            ),
        ]
    )
    S.append(
        [
            Paragraph("7. REST API quick start", H1),
            B(
                "Start the server, then open <b>http://localhost:8000/docs</b> for interactive documentation. Import <b>docs/postman_collection.json</b> into Postman (variable baseUrl). All responses are JSON; invalid parameters return 400, "
                "unknown tickers 404 and a missing database 503."
            ),
            T(
                ["Endpoint", "Returns"],
                [
                    [
                        "GET /api/v1/health",
                        "Status, row counts of all tables, uptime, version",
                    ],
                    [
                        "GET /api/v1/companies?sector=&search=",
                        "Company list with latest ROE and ROCE",
                    ],
                    [
                        "GET /api/v1/companies/{ticker}",
                        "Profile, KPIs, pros/cons, peer groups",
                    ],
                    [
                        "GET /api/v1/companies/{ticker}/pl | bs | cashflow",
                        "Statements; from_year / to_year filters",
                    ],
                    ["GET /api/v1/companies/{ticker}/ratios", "All KPIs by year"],
                    ["GET /api/v1/companies/{ticker}/tearsheet", "PDF download"],
                    [
                        "GET /api/v1/screener?min_roe=15&max_de=1",
                        "Ranked screen result",
                    ],
                    [
                        "GET /api/v1/sectors and /sectors/{sector}/companies",
                        "Sector medians and members",
                    ],
                    ["GET /api/v1/peers/{group}", "Percentile ranks"],
                    [
                        "GET /api/v1/companies/{ticker}/peers/compare",
                        "Radar data vs group average and benchmark",
                    ],
                    ["GET /api/v1/market-cap/{ticker}", "Simulated multiples by year"],
                    ["GET /api/v1/portfolio/stats", "P10-P90 of 10 KPIs"],
                    ["GET /api/v1/companies/{ticker}/documents", "Annual-report links"],
                ],
                [8, 9.5],
            ),
            Paragraph("Examples", H2),
            Paragraph(
                'curl "http://localhost:8000/api/v1/screener?min_roe=15&amp;max_de=1&amp;sector=Information%20Technology"',
                c.CELL,
            ),
            Paragraph(
                "curl http://localhost:8000/api/v1/companies/TCS/ratios?year=2024",
                c.CELL,
            ),
            Paragraph(
                "Years accept YYYY or YYYY-MM (fiscal-year end). Ticker case does not matter. The screener uses the same engine as the dashboard.",
                SMALL,
            ),
        ]
    )
    S.append(
        [
            Paragraph("8. Where to find outputs", H1),
            T(
                ["File", "Content"],
                [
                    [
                        "output/valuation_summary.xlsx, valuation_flags.csv",
                        "Multiples, FCF yield, flags (simulated data)",
                    ],
                    [
                        "output/cashflow_intelligence.xlsx, distress_alerts.csv",
                        "Quality, CapEx, conversion, distress",
                    ],
                    [
                        "output/pros_cons_generated.csv",
                        "445 rule-based entries with confidence",
                    ],
                    [
                        "output/analysis_parsed.csv, cross_validation.csv",
                        "Parsed analysis.xlsx and comparison with the engine",
                    ],
                    [
                        "output/cluster_labels.csv, cluster_profile.csv",
                        "KMeans result and profiles",
                    ],
                    [
                        "output/portfolio_stats.csv, outlier_report.csv, correlation_matrix.csv",
                        "Distribution, outliers, correlations",
                    ],
                    [
                        "output/load_audit.csv, validation_failures.csv",
                        "ETL audit and every data-quality finding",
                    ],
                    ["reports/tearsheets/", "92 two-page company PDFs"],
                    ["reports/sector/", "One report per sector (10)"],
                    ["reports/portfolio/", "Portfolio summary, one page per company"],
                    [
                        "docs/data_findings.md",
                        "All source-data problems found and how each was handled",
                    ],
                    [
                        "docs/acceptance_report.md, acceptance_checklist.pdf",
                        "The 20 acceptance gates and the sign-off sheet",
                    ],
                ],
                [8.5, 9],
            ),
            Paragraph("Good practice", H2),
            *BUL(
                [
                    "Always quote the fiscal year; the latest year is FY2024 for most companies.",
                    "Cross-check an unusual number in the profile page and the source statement before relying on it.",
                    "Treat anything built on market cap or P/E as illustrative until real prices are loaded.",
                    "Log new data problems in docs/data_findings.md and add a rule to src/etl/validator.py.",
                ]
            ),
        ]
    )
    S.append(
        [
            Paragraph("9. Worked example: from screen to report", H1),
            B(
                "This walk-through uses the real data and takes about five minutes. Numbers are FY2024."
            ),
            T(
                ["Step", "Do this", "What you should see"],
                [
                    [
                        "1",
                        "Open Screener, click <b>Quality</b>",
                        "21 companies match (ROE 15%+, D/E under 1, FCF positive, revenue CAGR 10%+); IRCTC and Nestle rank near the top",
                    ],
                    [
                        "2",
                        "Move 'Max P/E' down to 40",
                        "The list shrinks live; the preset label disappears because you are now filtering custom",
                    ],
                    [
                        "3",
                        "Click CSV or Excel",
                        "A file with the visible columns; the Excel file has a dark header, filters and frozen panes",
                    ],
                    [
                        "4",
                        "Open Company Profile and pick TCS",
                        "ROE 50.9%, ROCE 60.2%, net margin 19.1%, D/E 0.09x, FCF Rs 50,429 Cr; green strengths such as 'debt free'",
                    ],
                    [
                        "5",
                        "Open Peers, group IT Services",
                        "TCS is the benchmark; the radar shows TCS against the group average; the percentile table colours each metric",
                    ],
                    [
                        "6",
                        "Open Cash Flow, tick 'Distress signal only'",
                        "Four non-financial companies: BHEL, GRASIM, M&M, TVSMOTOR (negative operating cash flow funded by financing)",
                    ],
                    [
                        "7",
                        "Download the tearsheet from the profile page",
                        "A two-page PDF with KPIs, charts, cash-flow intelligence and pros/cons",
                    ],
                    [
                        "8",
                        "Ask the API the same question",
                        "GET /api/v1/screener?min_roe=15&max_de=1 returns the same companies the engine returns",
                    ],
                ],
                [1.2, 6.3, 10],
            ),
            Spacer(1, 6),
            B(
                "Tip: compare the screener result with the Cash Flow page. A company can screen well on ROE yet show accrual risk (CFO / PAT under 0.5), which is a reason to read its cash-flow statement."
            ),
        ]
    )
    S.append(
        [
            Paragraph("10. Frequently asked questions", H1),
            T(
                ["Question", "Answer"],
                [
                    [
                        "Why is a company missing from the dashboard?",
                        "Only the 92 tickers in companies.xlsx load. WIPRO, VEDL, ZOMATO, ULTRACEMCO, UNIONBANK, UNITDSPR, VBL and ZYDUSLIFE are rejected as orphans (rule DQ-03); see output/validation_failures.csv.",
                    ],
                    [
                        "Why does a bank show n/m for ROCE?",
                        "ROCE, D/E and operating margin do not describe a lender. Use ROE, net margin and growth for financials.",
                    ],
                    [
                        "Why is BEL / HAL / INDIGO / LT ROE blank?",
                        "Their balance sheets are on a different scale than their P&L in the source file (DQ-17). P&L and cash-flow KPIs are still available.",
                    ],
                    [
                        "Why does Hero MotoCorp show a 13.9% margin when the source said 86%?",
                        "The source had operating profit and OPM columns swapped for 9 companies; the ETL swaps them back (DQ-18).",
                    ],
                    [
                        "Are P/E and market cap real?",
                        "No. market_cap.xlsx and stock_prices.xlsx are simulated. They are labelled SIMULATED and must not support investment conclusions.",
                    ],
                    [
                        "What does a CAGR of blank mean?",
                        "The base year was zero or negative (turnaround), the company moved to a loss, or there is not enough history. The flag is stored in cagr_flags.",
                    ],
                    [
                        "Why do two people get different quality scores?",
                        "Scores are scaled within the year and within financial / non-financial groups, so they change if companies are added or the year changes.",
                    ],
                    [
                        "How do I add a new screen?",
                        "Add a preset to config/screener_config.yaml (filters, rank_by); no code change is needed. Restart the dashboard.",
                    ],
                    [
                        "The dashboard is slow after a rebuild",
                        "Restart it so the 10-minute query cache is cleared.",
                    ],
                ],
                [5.7, 11.8],
            ),
        ]
    )
    return S


def make_guide(path: Path = ROOT / "docs" / "analyst_guide.pdf") -> Path:
    """Build the guide; each section starts on a new page."""
    path.parent.mkdir(exist_ok=True)
    story = []
    for i, sec in enumerate(sections()):
        story += ([PageBreak()] if i else []) + [c.fit(sec)]
    doc = SimpleDocTemplate(
        str(path),
        pagesize=c.A4,
        leftMargin=c.MARGIN,
        rightMargin=c.MARGIN,
        topMargin=c.MARGIN + 0.2 * cm,
        bottomMargin=c.MARGIN + 0.2 * cm,
        title="N100 Analyst Guide",
        author="N100 Financial Intelligence Platform",
    )
    deco = c.page_decor("Analyst Guide")
    doc.build(story, onFirstPage=deco, onLaterPages=deco)
    return path


if __name__ == "__main__":
    from pypdf import PdfReader

    p = make_guide()
    print(p, len(PdfReader(p).pages), "pages")
