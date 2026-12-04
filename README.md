# N100 Financial Intelligence Platform

Analytics platform for 92 Nifty 100 companies built from 12 Bluestock Excel datasets:
**ETL -> SQLite -> 50+ KPIs -> screener -> peers -> valuation -> NLP -> cash-flow intelligence -> clusters -> PDF reports -> Streamlit dashboard -> REST API.**

> **Evaluators:** start with [`EVALUATION.md`](EVALUATION.md) - sprint-by-sprint map of every task, file and check command.

## Status
| Sprint | Theme | Status |
|---|---|---|
| 1 | ETL, data-quality rules, SQLite | Done |
| 2 | Ratio engine, capital allocation, ROCE notes | Done |
| 3 | Screener, peer comparison, Excel exports, radar charts | Done |
| 4 | Streamlit dashboard (8 spec screens + 2), valuation module | Done |
| 5 | NLP pros/cons, cash-flow intelligence, 92 tearsheets + sector and portfolio PDFs | Done |
| 6 | KMeans clustering, 16-endpoint API, tests, analyst guide, acceptance | Done |

310 tests pass (81% coverage). Acceptance gates: 18 PASS, 1 FAIL (explained, source data), 1 MANUAL. Deliverables: 21 PASS, 2 PARTIAL. See `docs/acceptance_report.md` and `docs/deliverables_status.md`.

## Quick start
```powershell
python -m venv .venv ; .venv\Scripts\activate          # Linux / macOS: python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m src.pipeline                  # rebuilds EVERYTHING in the right order (the ETL step wipes derived tables)
python -m pytest                        # 310 tests
streamlit run src/dashboard/app.py      # http://localhost:8501
uvicorn src.api.main:app --port 8000    # http://localhost:8000/docs
python -m src.acceptance --full         # the 20 acceptance gates
```
`make all` does the same on systems with make. Optional: `python -c "import nltk; nltk.download('vader_lexicon')"` for better sentiment scores (a fallback lexicon is used otherwise).

## Layout
`data/` sources and database - `src/etl` `src/analytics` `src/screener` `src/nlp` `src/reports` `src/dashboard` `src/api` - `config/` - `tests/` - `output/` CSV and Excel deliverables - `reports/` PDFs and radar charts - `docs/` retros, findings, guides, API spec.

## Dashboard screens
Look and feel (page background, left sidebar and page list) lives in `src/dashboard/utils/style.py` and `.streamlit/config.toml`; cards, charts and tables are untouched.

| Page | What it shows |
|---|---|
| Home | 6 KPI tiles, sector donut, top-5 quality scores, fiscal-year selector |
| Company Profile | Search, company card with logo, 6 KPI tiles, revenue / profit, ROE-ROCE, balance-sheet and cash-flow charts, pros and cons, tearsheet download |
| Screener | 10 sliders, 6 preset buttons that fill them, live results, CSV / Excel download |
| Peers | Radar vs peer average and benchmark, KPI table, percentile heat-map, gap vs benchmark |
| Trends | Up to 3 metrics with YoY labels |
| Sectors | Revenue vs ROE bubble chart, sector medians |
| Capital Allocation | Treemap of cash-flow patterns with drill-down |
| Annual Reports | BSE report links, red badge for unavailable years |
| Valuation, Cash Flow | Flags (simulated data); earnings quality, CapEx, distress |

## Things to know before quoting a number
* 8 tickers present in the financial files but missing from `companies.xlsx` are rejected; SBIN has no balance sheet; four companies' balance sheets are on the wrong scale and 107 P&L rows had swapped columns - all handled and logged (`docs/data_findings.md`).
* Market cap, P/E, P/B, EV/EBITDA and stock prices are **simulated**.
* Banks, NBFCs and insurers: ROCE, D/E and operating margin are not meaningful and are shown as n/m.
* matplotlib is optional (some Windows policies block it): everything works without it; PDFs then use built-in charts.
* If FastAPI and Streamlit report a Starlette version conflict: `pip install -U fastapi uvicorn`.
