PY ?= python3
.PHONY: report exports deliverables api clusters pipeline all load ratios peers valuation nlp cashflow reports test dashboard clean
pipeline:   ## one command: ETL -> ratios -> peers -> valuation -> nlp -> cashflow
	$(PY) -m src.pipeline
all: load ratios peers valuation nlp cashflow clusters reports
load:       ## ETL: 12 Excel files -> data/nifty100.db (+ output/load_audit.csv, validation_failures.csv)
	$(PY) -m src.etl.loader
ratios:     ## Ratio engine -> financial_ratios table, capital_allocation.csv, ratio_edge_cases.log
	$(PY) -m src.analytics.ratios
peers:      ## Peer percentiles + best-in-class / watch-list flags
	$(PY) -m src.analytics.peer
valuation:  ## output/valuation_summary.xlsx + valuation_flags.csv
	$(PY) -m src.analytics.valuation
nlp:        ## analysis_parsed.csv, cross_validation.csv, pros_cons_generated.csv, tag_validation_report.csv
	$(PY) -m src.nlp.run
cashflow:   ## cashflow_intelligence.xlsx + distress_alerts.csv
	$(PY) -m src.analytics.cashflow_kpis
exports:    ## screener_output.xlsx, peer_comparison.xlsx, reports/radar_charts/ (92 PNGs)
	$(PY) -m src.reports.exports
deliverables: ## status of the 23 deliverables
	$(PY) -m src.deliverables
clusters:   ## KMeans(5) -> cluster_labels.csv, portfolio_stats.csv, outlier_report.csv (+ reports/elbow_plot.png, reports/correlation_heatmap.png)
	$(PY) -m src.analytics.clustering
api:        ## REST API on http://localhost:8000/docs
	uvicorn src.api.main:app --port 8000
report:     ## alias of `reports`
	$(PY) -m src.reports.run
reports:    ## 92 tearsheets + sector reports + portfolio summary -> reports/
	$(PY) -m src.reports.run
test:       ## all tests + reports/pytest_report.html
	$(PY) -m pytest tests/ --html=reports/pytest_report.html --self-contained-html
dashboard:
	streamlit run src/dashboard/app.py
clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} + ; rm -rf .pytest_cache .coverage
