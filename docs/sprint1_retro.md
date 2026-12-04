# Sprint 1 retrospective - Data foundation (Days 1-7)

## Delivered
`src/etl/` (loader, 19 data-quality rules in validator.py, normaliser, repair.py, schema.sql), `data/nifty100.db`, `output/load_audit.csv`, `output/validation_failures.csv`,
`notebooks/exploratory_queries.sql` (10 queries), normaliser and DQ unit tests.

## What the data looked like (not what the spec said)
* Year labels are `Mar 2013`, `Dec 2012`, bare `2013`, `Mar-13`, `2024.5`, `Mar 2016 9m`, `TTM` - `normalize_year()` handles all; TTM rows go to their own table; `2024.5` is a parse error (orphans only).
* 8 tickers exist in the financial files but not in `companies.xlsx` (WIPRO, VEDL, ZOMATO, ULTRACEMCO, UNIONBANK, UNITDSPR, VBL, ZYDUSLIFE): rejected by DQ-03.
* Duplicate (company, year) rows (DQ-02), a ticker typo (`AGTL` for `ATGL`), SBIN without a balance sheet.
* Rules added after the dashboard exposed problems: DQ-17 (balance sheet on a different scale than the P&L), DQ-18 (operating profit and OPM columns swapped, 107 rows), DQ-19 (documented overrides).

## Decisions
Follow the detailed spec sections where the document contradicts itself; reject (not repair) orphan tickers; repair only when the evidence is exact (DQ-18 uses an accounting identity); keep every repair logged and reversible.

## Carry-over
Ask the data owner for the 8 missing tickers - it would raise financial_ratios from 1,073 to roughly 1,200 rows (gate AC-04).
