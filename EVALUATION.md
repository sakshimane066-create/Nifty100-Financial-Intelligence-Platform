# Evaluation guide - N100 Financial Intelligence Platform

One repository, all six sprints. Everything an evaluator needs is in this folder; nothing lives anywhere else.

**Status:** Sprints 1-6 complete - 310 automated tests pass (81% coverage), 18/20 acceptance gates pass (1 fails because of missing source rows, 1 is a manual visual check),
21 of 23 deliverables pass and 2 are partial for data reasons. Exact evidence: [`docs/acceptance_report.md`](docs/acceptance_report.md), [`docs/deliverables_status.md`](docs/deliverables_status.md).

## 1. Verify in 10 minutes
```powershell
pip install -r requirements.txt
python -m src.pipeline                 # rebuilds database, KPIs, NLP, clusters, exports (~15 s)
python -m pytest                       # expect: 310 passed
python -m src.acceptance --full        # expect: 18 PASS, 1 FAIL (AC-04), 1 MANUAL (AC-10)
python -m src.deliverables             # expect: 21 PASS, 2 PARTIAL
streamlit run src/dashboard/app.py     # dashboard: http://localhost:8501
uvicorn src.api.main:app --port 8000   # API docs: http://localhost:8000/docs
```
The PDF reports and radar charts are already generated and committed (`reports/`). Rebuilding them (`python -m src.pipeline --reports`) needs matplotlib for full-size PDFs.

## 2. Folder map
| Path | Contents |
|---|---|
| `data/raw`, `data/supporting` | The 12 source Excel files (read-only); `data/nifty100.db` is the built SQLite database |
| `src/etl` | Loader, 19 data-quality rules, normalisers, repairs, schema (Sprint 1) |
| `src/analytics` | Ratio engine, ROCE notes, peers, valuation, cash-flow intelligence, clustering (Sprints 2-6) |
| `src/screener`, `config/` | Screener engine and `screener_config.yaml`, `company_overrides.yaml` (Sprint 3) |
| `src/dashboard` | Streamlit app: `app.py`, `pages/01..10`, `utils/` (Sprint 4) |
| `src/nlp`, `src/reports` | Pros/cons, parser, tagger; PDFs, Excel exports, radar charts, analyst guide (Sprint 5) |
| `src/api` | FastAPI service, 16 endpoints (Sprint 6) |
| `src/pipeline.py`, `src/acceptance.py`, `src/deliverables.py` | One-command rebuild, acceptance gates, deliverables checker |
| `tests/` | 310 tests: `etl`, `dq`, `kpi`, `nlp`, `ml`, `api`, `dashboard`, `reports` |
| `output/` | CSV / Excel deliverables | 
| `reports/` | `tearsheets/` (92 PDFs), `sector/` (10), `portfolio/`, `radar_charts/` (92 PNGs) |
| `docs/` | Retros, data findings, QA log, performance notes, analyst guide, OpenAPI, Postman, acceptance and deliverables reports |

## 3. Sprint by sprint
| Sprint | Plan tasks | Where to look | How to check |
|---|---|---|---|
| **1** Foundation (D1-7) | Project structure; loader with `header=1`; year and ticker normalisers; schema validator; SQLite schema and loader; supplementary files; audit log; SQL exploration | `src/etl/`, `output/load_audit.csv`, `output/validation_failures.csv`, `notebooks/exploratory_queries.sql`, `docs/sprint1_retro.md` | `pytest tests/etl tests/dq`; open the two CSVs |
| **2** Ratio engine (D8-14) | Profitability, leverage, CAGR, cash-flow KPIs; populate `financial_ratios`; bank ROCE approach; edge-case log | `src/analytics/ratios.py`, `output/capital_allocation.csv`, `output/ratio_edge_cases.log`, `output/sector_roce_notes.csv`, `docs/sprint2_retro.md` | `pytest tests/kpi`; gate AC-05 / AC-06 in the acceptance report |
| **3** Screener and peers (D15-21) | Filter engine; 6 presets; ranking; peer percentiles; radar charts; peer workbook | `src/screener/`, `config/screener_config.yaml`, `output/screener_output.xlsx`, `output/peer_comparison.xlsx`, `reports/radar_charts/`, `docs/sprint3_retro.md` | Open the two workbooks; `pytest tests/reports/test_exports.py` |
| **4** Dashboard and valuation (D22-28) | App scaffold; Home; Profile; Screener; Peers; Trends; Sectors; Capital; Reports page; valuation; QA | `src/dashboard/`, `src/analytics/valuation.py`, `output/valuation_summary.xlsx`, `output/valuation_flags.csv`, `docs/dashboard_qa.md`, `docs/sprint4_retro.md` | `streamlit run src/dashboard/app.py`; `pytest tests/dashboard` |
| **5** Intelligence and reports (D29-35) | Analysis parser; pros/cons generator; cash-flow intelligence; tearsheets, sector and portfolio PDFs | `src/nlp/`, `src/analytics/cashflow_kpis.py`, `src/reports/`, `output/pros_cons_generated.csv`, `output/cashflow_intelligence.xlsx`, `reports/`, `docs/sprint5_retro.md` | Open `reports/tearsheets/TCS_tearsheet.pdf`; `pytest tests/nlp tests/reports` |
| **6** API, clustering, QA (D36-45) | KMeans and statistics; 16-endpoint API; 60+ tests; load test; analyst guide; acceptance sign-off | `src/analytics/clustering.py`, `src/api/`, `docs/openapi.json`, `docs/postman_collection.json`, `docs/pytest_report.html`, `docs/perf_notes.md`, `docs/analyst_guide.pdf`, `docs/acceptance_checklist.pdf`, `docs/sprint6_retro.md` | `pytest tests/api tests/ml`; `python tests/api/load_test.py` |
| **Deliverables checklist** | All 23 outputs | [`docs/deliverables_status.md`](docs/deliverables_status.md) | `python -m src.deliverables` |

## 4. Known deviations (all explained in `docs/data_findings.md`)
* **92 companies:** 8 tickers in the financial files (WIPRO, VEDL, ZOMATO, ULTRACEMCO, UNIONBANK, UNITDSPR, VBL, ZYDUSLIFE) are not in `companies.xlsx` and are rejected, so `financial_ratios` has 1,073 rows (spec: 1,184+; gate AC-04, deliverable D-05).
* **10 sectors, not 11** in the data, so 10 sector reports (D-17).
* **Source errors repaired or flagged:** 4 balance sheets on the wrong scale (DQ-17), 107 rows with swapped operating-profit columns (DQ-18), LT description and ABB sector (DQ-19), SBIN without a balance sheet, dead logo URLs.
* **Simulated data:** market cap, P/E, P/B, EV/EBITDA, stock prices - labelled SIMULATED wherever shown.
* **Spec contradictions** (14 vs 16 DQ rules, 5 vs 8 screens, 50/30/20 vs 35/30/20/15 weights): the detailed sections were followed.
