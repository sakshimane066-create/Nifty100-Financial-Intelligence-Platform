# Sprint 2 retrospective - Financial ratio engine (Days 8-14)

## Delivered
`src/analytics/ratios.py` (pure KPI functions + engine), `financial_ratios` table (1,073 rows, 47 columns), `output/capital_allocation.csv`, `output/ratio_edge_cases.log`,
`output/sector_roce_notes.csv` (sector-relative ROCE and cross-check vs companies.xlsx), KPI unit tests.

## Validation
Engine vs the Bluestock pre-computed table on 1,041 matched company-years: net margin, ROE, D/E, free cash flow and asset turnover agree on more than 99.8% of rows.
Revenue CAGR hand-checked for TCS, INFY, RELIANCE (gate AC-05). ROCE cross-check: 57 OK, 7 diverge from the source snapshot, 23 financials not meaningful, 4 scale-suspect, 1 without a source value.

## Findings
* Source `book_value_per_share` looks inverted (divides by equity_capital x face_value); the engine follows the specified formula and agrees with companies.book_value for 90% of companies.
* Source OPM is not a percentage for banks; the engine always uses operating_profit / sales.
* CapEx = |investing cash flow| and FCF = CFO + CFI are proxies (as specified) and can include non-CapEx flows.

## Decisions
CAGR returns blank with a stored flag for turnaround, loss and zero-base cases; financials skip D/E, ROCE and OPM-based scoring; a quality score needs 3 of its 4 inputs.
