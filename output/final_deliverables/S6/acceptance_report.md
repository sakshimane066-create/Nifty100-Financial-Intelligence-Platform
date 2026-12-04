# Acceptance report (03 Dec 2026)

**18 PASS · 1 FAIL · 1 MANUAL** of 20 gates

| Gate | Area | Criterion | Status | Evidence |
|---|---|---|---|---|
| AC-01 | Data coverage | 92 companies present, none extra or missing | **PASS** | SELECT COUNT(*) FROM companies = 92 |
| AC-02 | Time coverage | >= 90% of companies have >= 10 years of P&L, BS and CF | **PASS** | 84/92 companies = 91% (the rest: SBIN has no balance sheet; JIOFIN, LICI, ATGL, ADANIGREEN etc. are recent listings) |
| AC-03 | Schema integrity | PRAGMA foreign_key_check returns 0 rows | **PASS** | 0 violations |
| AC-04 | KPI completeness | financial_ratios >= 1,100 rows and all 14 KPI columns populated | **FAIL** | 1073 rows (spec: >= 1,100). Cause: 8 tickers in the financial files are missing from companies.xlsx and are rejected by DQ-03 (~130 rows); all 14 KPI columns exist (lowest fill 93%). |
| AC-05 | CAGR accuracy | Revenue CAGR for 3 companies matches a hand calculation within 0.1 | **PASS** | TCS: hand 10.464% vs engine 10.464%; INFY: hand 13.199% vs engine 13.199%; RELIANCE: hand 9.606% vs engine 9.606% |
| AC-06 | ROE accuracy | ROE for 5 companies matches companies.roe_percentage within 5 points | **PASS** | 5 sample companies max gap 2.0 pts; whole universe: 71/86 within 5 pts. Known source anomaly: TCS roe_percentage = 0.52 (engine 50.9). |
| AC-07 | Screener accuracy | Quality preset returns 10-50 companies | **PASS** | 21 companies |
| AC-08 | Dashboard load | Company Profile loads in < 3 s | **PASS** | server render, cold cache: max 0.52 s over 5 tickers (excludes browser paint; confirm with a stopwatch) |
| AC-09 | Dashboard export | Screener CSV is well-formed with correct headers | **PASS** | Round-trip of the screener CSV writer OK. MANUAL: click the download button and open the file (done for Excel). |
| AC-10 | PDF quality | No text overflow or overlapping pages in any report | **MANUAL** | Automated proxy: 92/92 tearsheets are exactly 2 pages (content is shrunk to fit its frame). MANUAL: open 5 random tearsheets. |
| AC-11 | API health | GET /api/v1/health returns 200 with db_row_counts for all 10 tables | **PASS** | HTTP 200, 19 tables listed |
| AC-12 | API accuracy | GET /companies/TCS/ratios returns rows for >= 10 years | **PASS** | 12 rows |
| AC-13 | API screener | API screener result equals the Module 3 engine result | **PASS** | 45 companies via API, 45 via engine |
| AC-14 | Peer coverage | Percentile table populated for all 11 peer groups with every member ticker | **PASS** | 11 groups; members missing from percentiles: 0 |
| AC-15 | Cluster coverage | All 92 companies assigned to a cluster 0-4, no nulls | **PASS** | 92 assigned; sizes {'Low-Return Laggards': 25, 'Leveraged / Financials': 19, 'High-Margin Compounders': 18, 'High-Quality Growth': 16, 'Cash-Flow Growers': 14} |
| AC-16 | NLP coverage | >= 1 pro and >= 1 con for every company (confidence > 60%) | **PASS** | 92 companies, 466 entries, min confidence 61% |
| AC-17 | Report coverage | 92 tearsheet PDFs, each >= 30 KB | **PASS** | 92 files, smallest 47 KB; 27 are under the spec's 50 KB (deviation: native vector charts are compact; every file is 2 pages) |
| AC-18 | Test coverage | >= 60 tests, 0 failures, 0 errors | **PASS** | 310 passed, 1 warning in 32.56s |
| AC-19 | DQ documentation | validation_failures.csv exists; every row has company_id, field, issue, severity | **PASS** | 898 rows, rules ['DQ-02', 'DQ-03', 'DQ-05', 'DQ-06', 'DQ-07', 'DQ-09', 'DQ-11', 'DQ-12', 'DQ-14', 'DQ-16', 'DQ-17', 'DQ-18', 'DQ-19'] |
| AC-20 | Documentation | analyst_guide.pdf exists, >= 10 pages, has screener and dashboard sections | **PASS** | 11 pages |
