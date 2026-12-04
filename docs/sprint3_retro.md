# Sprint 3 retrospective - Screener and peer comparison (Days 15-21)

## Delivered
`src/screener/engine.py` + `config/screener_config.yaml` (18 filters, 6 presets, composite score 35/30/20/15), `src/analytics/peer.py` (percentiles for 11 groups, best-in-class and watch-list flags),
`output/screener_output.xlsx` (6 preset sheets, 23 KPI columns, colour-coded), `output/peer_comparison.xlsx` (11 sheets, 20 metrics), `reports/radar_charts/` (92 PNGs).

## Results (FY2024)
Quality Compounder 21, Value Pick 2, Growth Accelerator 18, Dividend Champion 30, Debt-Free Blue Chip 15, Turnaround Watch 33. Value Pick is small because P/E and P/B come from the simulated dataset.

## Findings and decisions
* Banks and insurers must not pass a "debt-free" screen through the D/E carve-out - that preset disables the carve-out.
* Only 55 companies belong to a peer group; the radar PNGs for the other companies use their sector as the comparison group and say so on the chart.
* Peer percentiles are oriented so 1 is always best (D/E inverted).
