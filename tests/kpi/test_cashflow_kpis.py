import numpy as np
import pandas as pd
import pytest

from src.analytics import cashflow_kpis as ci


@pytest.mark.parametrize(
    "x,exp",
    [
        (1.2, "High Quality"),
        (0.3, "Accrual Risk"),
        (0.8, "Moderate"),
        (0.5, "Moderate"),
        (1.0, "Moderate"),
        (None, "Insufficient data"),
        (np.nan, "Insufficient data"),
    ],
)
def test_cfo_quality_label(x, exp):
    assert ci.cfo_quality_label(x) == exp


@pytest.mark.parametrize(
    "x,exp",
    [
        (2.0, "Asset Light"),
        (3.0, "Moderate"),
        (8.0, "Moderate"),
        (12.0, "Capital Intensive"),
        (None, "Insufficient data"),
    ],
)
def test_capex_label(x, exp):
    assert ci.capex_label(x) == exp


@pytest.mark.parametrize(
    "x,exp",
    [
        (75, "Efficient"),
        (45, "Moderate"),
        (10, "CapEx Heavy"),
        (None, "Insufficient data"),
    ],
)
def test_fcf_tier(x, exp):
    assert ci.fcf_tier(x) == exp


def test_deleveraging_and_distress():
    assert (
        ci.is_deleveraging(-50, 80, 100)
        and not ci.is_deleveraging(-50, 120, 100)
        and not ci.is_deleveraging(20, 80, 100)
    )
    assert (
        ci.is_distress(-10, 30)
        and not ci.is_distress(10, 30)
        and not ci.is_distress(-10, -5)
        and not ci.is_distress(np.nan, 5)
    )


def test_avg_cfo_to_pat_is_mean_of_yearly_ratios_and_skips_loss_years():
    cfo, pat = pd.Series([100, 200, 300, 50, 120.0]), pd.Series(
        [100, 100, 100, -10, 100.0]
    )
    assert ci.avg_cfo_to_pat(cfo, pat) == pytest.approx(
        (1 + 2 + 3 + 1.2) / 4
    )  # the loss year is skipped
    assert np.isnan(
        ci.avg_cfo_to_pat(pd.Series([1, 2.0]), pd.Series([1, 1.0]))
    )  # fewer than 3 valid years
    assert (
        ci.avg_cfo_to_pat(pd.Series([1000.0] * 5), pd.Series([1.0] * 5)) == 6
    )  # capped


def _hist(cfo, cff, fin=0, debt=None):
    n = len(cfo)
    return pd.DataFrame(
        dict(
            company_id="X",
            fy=range(2024 - n + 1, 2025),
            year="y",
            is_financial=fin,
            sales_cr=1000.0,
            operating_profit_cr=200.0,
            net_profit_cr=100.0,
            cfo=cfo,
            fcf=cfo,
            capex_cr=50.0,
            capex_intensity_pct=5.0,
            total_debt_cr=debt if debt is not None else 100.0,
            capital_allocation="Reinvestor",
            cfi=-50.0,
            cff=cff,
        )
    )


def test_required_columns_are_all_present():
    rows, _ = ci.build_intelligence(_hist([100] * 5, [-5] * 5))
    assert set(ci.REQUIRED) - {"sector"} <= set(rows.columns)


def test_distress_company_is_flagged_and_financial_is_not():
    rows, alerts = ci.build_intelligence(
        _hist([100, 100, 100, -20, -30], [-5, -5, -5, 40, 50])
    )
    assert (
        rows.iloc[0]["distress_flag"] == 1
        and rows.iloc[0]["distress_years_3y"] == 2
        and len(alerts) == 2
    )
    rows_f, alerts_f = ci.build_intelligence(
        _hist([100, 100, 100, -20, -30], [-5, -5, -5, 40, 50], fin=1)
    )
    assert (
        rows_f.iloc[0]["distress_flag"] == 0
        and alerts_f.empty
        and rows_f.iloc[0]["cfo_quality_label"] == ci.NA_FIN
    )


def test_quality_and_capex_labels_from_history():
    rows, _ = ci.build_intelligence(_hist([150] * 5, [-5] * 5))
    r = rows.iloc[0]
    assert (
        r["cfo_quality_label"] == "High Quality"
        and r["cfo_quality_score"] == 1.5
        and r["capex_label"] == "Moderate"
        and r["capex_intensity_pct"] == 5.0
    )


def test_deleveraging_flag_from_history():
    debt = pd.Series([200, 180, 160, 140, 120.0])
    rows, _ = ci.build_intelligence(_hist([100] * 5, [-30] * 5, debt=debt))
    assert (
        rows.iloc[0]["deleveraging_flag"] == 1
        and rows.iloc[0]["deleveraging_years_5y"] == 4
    )


def _ratios():
    return pd.DataFrame(
        dict(
            company_id=["A"] * 3 + ["B"] * 2,
            fy=[2022, 2023, 2024, 2023, 2024],
            is_latest=[0, 0, 1, 0, 1],
            capital_allocation=[
                "Reinvestor",
                "Reinvestor",
                "Distress Signal",
                "Harvester",
                "Harvester",
            ],
            cfo_sign=[1, 1, -1, 1, 1],
            cfi_sign=[-1, -1, -1, 1, 1],
            cff_sign=[-1, -1, 1, -1, -1],
        )
    )


def test_pattern_changes_find_year_over_year_moves():
    ch = ci.pattern_changes(_ratios())
    assert (
        len(ch) == 1
        and ch.iloc[0]["from_pattern"] == "Reinvestor"
        and ch.iloc[0]["to_pattern"] == "Distress Signal"
        and ch.iloc[0]["is_latest_transition"] == 1
    )


def test_capital_distribution_has_all_8_sign_patterns():
    lab, signs = ci.capital_distribution(_ratios())
    assert (
        lab["companies"].sum() == 2
        and len(signs) == 8
        and signs["companies"].sum() == 2
    )
    assert signs.set_index("sign_pattern_cfo_cfi_cff").loc["(-,-,+)", "companies"] == 1


def test_verify_capital_allocation_detects_gaps(tmp_path):
    pd.DataFrame({"company_id": ["A", "A"], "pattern_label": ["x", "x"]}).to_csv(
        tmp_path / "c.csv", index=False
    )
    with pytest.raises(ValueError):
        ci.verify_capital_allocation(tmp_path / "c.csv", _ratios())


def test_cashflow_intelligence_table_92_rows_with_required_columns(conn):
    d = pd.read_sql("SELECT * FROM cashflow_intelligence", conn)
    assert (
        len(d) == 92
        and d.company_id.is_unique
        and list(d.columns[: len(ci.REQUIRED)]) == ci.REQUIRED
    )


def test_distress_alerts_have_values_and_pattern_files_exist(conn):
    from pathlib import Path

    out = Path(__file__).resolve().parents[2] / "output"
    a = pd.read_csv(out / "distress_alerts.csv")
    assert (
        {"cfo_cr", "cff_cr", "net_profit_cr"} <= set(a.columns)
        and (a["cfo_cr"] < 0).all()
        and (a["cff_cr"] > 0).all()
    )
    assert (
        len(pd.read_csv(out / "capital_allocation_signs.csv")) == 8
        and (out / "pattern_changes.csv").exists()
    )
