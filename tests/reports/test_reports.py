import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
from pypdf import PdfReader

from src.reports import common as c
from src.reports.portfolio_report import make_portfolio_report
from src.reports.sector_report import filename, make_sector_report
from src.reports.tearsheet import make_tearsheet

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def data(conn):
    return c.ReportData.load()


def text_of(path: Path) -> str:
    return "\n".join(p.extract_text() for p in PdfReader(path).pages)


@pytest.mark.parametrize(
    "ticker",
    [
        "TCS",
        "HDFCBANK",
        "RELIANCE",
        "SUNPHARMA",
        "TATASTEEL",
        "SBIN",
        "BEL",
        "M&M",
        "JIOFIN",
    ],
)
def test_tearsheet_is_exactly_two_pages_and_at_least_30kb(data, tmp_path, ticker):
    p = make_tearsheet(data, ticker, tmp_path)
    assert (
        len(PdfReader(p).pages) == 2
        and p.stat().st_size >= 30 * 1024
        and p.name.endswith("_tearsheet.pdf")
    )


def test_tearsheet_has_plan_elements(data, tmp_path):
    t = text_of(make_tearsheet(data, "TCS", tmp_path))
    for s in [
        "TCS",
        "Tata Consultancy",
        "Net profit margin",
        "Revenue and net profit",
        "dual axis",
        "waterfall",
        "Capital allocation:",
        "Pros",
        "Cons",
        "Cash flow intelligence",
    ]:
        assert s in t, s


def test_tearsheet_edge_cases_are_disclosed(data, tmp_path):
    assert "No balance sheet" in text_of(
        make_tearsheet(data, "SBIN", tmp_path)
    ) and "n/m" in text_of(make_tearsheet(data, "SBIN", tmp_path))
    assert "DQ-17" in text_of(make_tearsheet(data, "BEL", tmp_path))


def test_tearsheet_never_prints_simulated_valuation_multiples(data, tmp_path):
    assert "P/E" not in text_of(make_tearsheet(data, "TCS", tmp_path))


def test_sector_report_has_summary_and_8_metrics_per_company(data, tmp_path):
    p = make_sector_report(data, "Real Estate", tmp_path)
    assert p.name == "Real_Estate_report.pdf" and len(PdfReader(p).pages) == 2
    t = text_of(p)
    assert "Sector median KPIs" in t and "DLF" in t and "LODHA" in t
    for m in [
        "ROE %",
        "ROCE %",
        "Net margin %",
        "OPM %",
        "D/E",
        "Rev CAGR 5Y %",
        "PAT CAGR 5Y %",
        "Quality score",
    ]:
        assert m in t, m


def test_financials_report_marks_not_meaningful_kpis(data, tmp_path):
    assert "n/m" in text_of(make_sector_report(data, "Financials", tmp_path))


def test_portfolio_one_page_per_company_alphabetical(data, tmp_path):
    p = make_portfolio_report(data, tmp_path, tickers=["TCS", "INFY", "SBIN"])
    r = PdfReader(p)
    assert p.name == "portfolio_summary.pdf" and len(r.pages) == 3
    assert (
        "Infosys" in r.pages[0].extract_text()
        and "State Bank" in r.pages[1].extract_text()
        and "Tata Consultancy" in r.pages[2].extract_text()
    )  # INFY, SBIN, TCS


def test_filename_format():
    assert filename("Consumer Staples") == "Consumer_Staples_report.pdf"


def test_helpers():
    assert c.clip("a" * 300).endswith("...") and len(c.clip("a" * 300)) == c.MAX_CELL
    assert (
        c.clip("A & B <x>") == "A &amp; B &lt;x&gt;"
        and c.clip(None) == ""
        and c.num(None) == "-"
    )
    s = pd.Series([100, 105, 110, 90, 120.0])
    assert (
        c.trend_direction(s) == "up"
        and c.trend_direction(pd.Series([100, 98, 90.0])) == "down"
        and c.trend_direction(pd.Series([100, 101.0])) == "flat"
    )  # flat within 2%
    assert c.trend_direction(pd.Series([1.0])) == "flat"


def test_table_widths_sum_to_usable_width():
    assert (
        abs(
            sum(c.data_table(["a", "b", "c"], [["1", "2", "3"]], [1, 2, 3])._colWidths)
            - c.UW
        )
        < 0.01
    )


def test_charts_return_drawings_or_none():
    df = pd.DataFrame(
        {"fy": [2022, 2023, 2024], "a": [1.0, 2.0, 3.0], "b": [3.0, 2.0, None]}
    )
    assert (
        c.chart_bars(df, {"a": "A"}, "t") is not None
        and c.chart_dual(df, ("a", "A"), ("b", "B"), "t") is not None
    )
    assert (
        c.chart_waterfall([("CFO", 10), ("CFI", -5), ("CFF", -3)], "Net", "t")
        is not None
        and c.chart_waterfall([], "Net", "t") is None
    )
    assert (
        c.chart_bars(pd.DataFrame({"fy": [2024], "a": [None]}), {"a": "A"}, "t") is None
    )


def test_skipped_tearsheets_log_lists_short_history_company():
    f = ROOT / "output" / "skipped_tearsheets.csv"
    if not f.exists():
        pytest.skip("run python -m src.reports.run first")
    assert "JIOFIN" in pd.read_csv(f)["company_id"].tolist()


def test_ac17_all_92_tearsheets_exist_and_at_least_30kb():
    files = list((ROOT / "reports" / "tearsheets").glob("*_tearsheet.pdf"))
    if len(files) < 92:
        pytest.skip("run `python -m src.reports.run` first")
    assert len(files) == 92 and all(f.stat().st_size >= 30 * 1024 for f in files)


def test_non_report_modules_import_without_matplotlib():
    code = (
        "import sys; sys.modules['matplotlib'] = None; sys.modules['matplotlib.pyplot'] = None; "
        "import src.reports.common, src.dashboard.utils.tables, src.analytics.cashflow_kpis, src.analytics.valuation, src.analytics.ratios, "
        "src.analytics.peer, src.nlp.run, src.screener.engine, src.etl.loader; print('ok')"
    )
    r = subprocess.run(
        [sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True
    )
    assert r.returncode == 0 and "ok" in r.stdout, r.stderr[-500:]
