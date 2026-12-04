# Sprint 5 retrospective - Intelligence, NLP and PDF reports (Days 29-35)

## Delivered
`src/nlp/` (analysis parser, 12 pro + 12 con rules, description tagger, sentiment), `src/analytics/cashflow_kpis.py`, `src/reports/` (tearsheet, sector, portfolio, exports),
`output/pros_cons_generated.csv`, `analysis_parsed.csv`, `cross_validation.csv`, `cashflow_intelligence.xlsx`, `distress_alerts.csv`, `reports/tearsheets/` (92), `reports/sector/` (10), `reports/portfolio/`.

## Results
* analysis.xlsx has 4 companies (spec said about 8) and several formats beyond the spec regex (`TTM`, `Last Year`, negatives): 64 values parsed, 0 failures; 35 of 36 agree with the ratio engine (INFY 3Y sales growth is wrong in the source).
* 445 generated pros/cons for 92 companies, every entry above 60% confidence, at least one pro and one con per company.
* Tagger matches sectors.xlsx for 87% of companies; sentiment (VADER) agrees with the supplied labels on 75% (finance phrases fool a general lexicon, so it drives no rule).
* Cash flow: 50 high-quality-earnings companies, 4 accrual-risk, 4 non-financials with a distress pattern; banks are labelled Lending Growth, not Distress.

## Problems found while building
LT's description was the Wikipedia text for Lithuania; ABB's financials are Abbott India's (sector override). The sector list has 10 sectors, so 10 sector reports instead of 11.
matplotlib can be blocked by Windows Application Control, so it became optional (built-in vector charts take over; PDFs are smaller).
