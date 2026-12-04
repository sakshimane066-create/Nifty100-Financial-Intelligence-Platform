# Sprint 6 retrospective - API, clustering, final QA (Days 36-45)

## Delivered
`src/analytics/clustering.py` (KMeans 5 + numpy fallback, profiles, correlation heat-map, outliers, portfolio stats), `src/api/` (16 endpoints, 6 routers), `docs/openapi.json`, `docs/postman_collection.json`,
`docs/pytest_report.html`, `output/perf_notes.md`, `docs/analyst_guide.pdf` (11 pages), `src/acceptance.py` + `docs/acceptance_checklist.pdf`, `src/deliverables.py` + `docs/deliverables_status.md`.

## Results
310 tests pass, 81% coverage. Acceptance gates: 18 PASS, 1 FAIL (AC-04 row count, caused by the 8 tickers missing from companies.xlsx), 1 MANUAL (AC-10 visual check). Deliverables: 21 PASS, 2 PARTIAL (D-05, D-17), 0 FAIL.
Clusters: Low-Return Laggards 25, Leveraged / Financials 19, High-Margin Compounders 18, High-Quality Growth 16, Cash-Flow Growers 14.

## Performance finding (load test, 10 concurrent users)
The load test exposed a SQLite thread-safety bug that unit tests missed (fixed: one connection per request) and a screener bottleneck (fixed with a version-aware cache: 15 to 32 requests per second, p95 907 ms to 371 ms).

## Lessons
Run the whole pipeline in order (the ETL step wipes derived tables), keep optional libraries optional, and keep a checker (acceptance + deliverables) that proves each claim instead of asserting it.

## Final alignment (board check)
* API routers split per topic: `companies`, `documents`, `valuation`, `portfolio`, `screener`, `sectors`, `peers`, `reports`, `health` (still 16 endpoints).
* CORS (GET, any origin) and request-logging middleware added to `src/api/main.py`.
* `elbow_plot.png` and `correlation_heatmap.png` now live in `reports/`.
* API tests split into `tests/api/test_health.py`, `test_companies.py`, `test_screener.py`, `test_sectors.py` (shared fixture in `conftest.py`).
* `pyproject.toml` added; `black` and `ruff check` pass on `src/` and `tests/`.
* AC-17: the Sprint 5 and 6 boards set the tearsheet gate at 30 KB (the PDF project document says 50 KB). All 92 tearsheets are 2 pages and at least 46 KB; 27 are below 50 KB because the charts are compact vector graphics.
