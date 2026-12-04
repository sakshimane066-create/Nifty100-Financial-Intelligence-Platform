import numpy as np
import pandas as pd
import pytest

from src.nlp import parser, sentiment, tagger
from src.nlp import pros_cons_generator as pros_cons


@pytest.mark.parametrize(
    "raw,exp",
    [
        ("10 Years: 21%", ("10Y", 10, 21.0)),
        ("5 Years:       22%", ("5Y", 5, 22.0)),
        ("5 Years          14%", ("5Y", 5, 14.0)),
        ("TTM:            47%", ("TTM", None, 47.0)),
        ("1 Year:        -2%", ("1Y", 1, -2.0)),
        ("Last Year:    17%", ("LastYear", 1, 17.0)),
        ("3 Years: 12.5%", ("3Y", 3, 12.5)),
    ],
)
def test_parse_cell_variants(raw, exp):
    assert parser.parse_cell(raw) == exp


@pytest.mark.parametrize(
    "raw", ["garbage", "10 Years", "", None, 42, "about 5 years 10%"]
)
def test_parse_cell_rejects(raw):
    assert parser.parse_cell(raw) is None


def test_unknown_format_is_logged():
    df = pd.DataFrame(
        {
            "company_id": ["X"],
            "compounded_sales_growth": ["N/A"],
            "compounded_profit_growth": ["5 Years: 9%"],
            "stock_price_cagr": [None],
            "roe": [None],
        }
    )
    ok, bad = parser.parse_analysis(df)
    assert len(ok) == 1 and len(bad) == 1 and bad.iloc[0]["raw"] == "N/A"


def test_cross_validation_flags_large_gap():
    parsed = pd.DataFrame(
        [
            dict(
                company_id="A",
                metric_type="sales_growth_cagr",
                period="3Y",
                period_years=3,
                value_pct=5.0,
            )
        ]
    )
    ratios = pd.DataFrame(
        [
            dict(
                company_id="A",
                fy=2024,
                revenue_cagr_3y=15.0,
                pat_cagr_3y=1.0,
                return_on_equity_pct=10.0,
            )
        ]
    )
    cv = parser.cross_validate(parsed, ratios)
    assert cv.iloc[0]["flag"] == "DIVERGES" and cv.iloc[0]["diff_pts"] == 10.0


def test_tagger_word_boundary_and_validation():
    assert (
        tagger.tag_description("A leading private sector bank offering loans")[0]
        == "Financials"
    )
    assert (
        tagger.tag_description("Sells soil conditioners")[0] != "Energy"
    )  # 'oil' must not match inside 'soil'
    assert tagger.tag_description(None)[0] is None
    rep = tagger.validation_report(
        pd.DataFrame({"id": ["A"], "about_company": ["pharmaceutical company"]}),
        pd.DataFrame({"company_id": ["A"], "broad_sector": ["Healthcare"]}),
    )
    assert rep.iloc[0]["match"] == 1


def test_sentiment_range_and_blank():
    assert -1 <= sentiment.score("Company has a good track record") <= 1
    assert sentiment.score("") == 0.0 and sentiment.score(None) == 0.0


def _f(**kw):
    base = dict(
        company_id="X",
        is_financial=0,
        years=12,
        roe_last3=None,
        roe_last4=None,
        opm_last4=None,
        de_last4=None,
        eps_last4=None,
        sales_last3=None,
        fcf_pos_run=0,
        fcf_neg_run=0,
        fcf_latest=np.nan,
        debt_free_interest=False,
        dividend_yield=np.nan,
        assets_change=np.nan,
        debt_change=np.nan,
        opm_latest=np.nan,
        payout_latest=np.nan,
        net_profit_latest=100.0,
        net_debt_ebitda=np.nan,
        roce_pct=np.nan,
        debt_to_equity=np.nan,
        revenue_cagr_5y=np.nan,
        pat_cagr_5y=np.nan,
        eps_cagr_5y=np.nan,
        net_profit_margin_pct=np.nan,
        interest_coverage=np.nan,
        return_on_equity_pct=np.nan,
    )
    base.update(kw)
    return base


def _gen(rows):
    feats = pd.DataFrame(rows)
    return pros_cons.generate(feats, pd.Series({r["company_id"]: "S" for r in rows}))


def _ids(out, kind):
    return set(out[out.type == kind].rule_id)


def test_there_are_12_pro_and_12_con_rules():
    assert len(pros_cons.PRO_RULES) == 12 and len(pros_cons.CON_RULES) == 12


def test_each_pro_rule_fires_on_its_trigger_with_the_plan_text():
    cases = {
        "PRO_01_ROE_ABOVE_20_SUSTAINED": (
            dict(roe_last3=[25, 26, 27]),
            "Consistently high return on equity above 20% demonstrates exceptional capital efficiency",
        ),
        "PRO_02_FCF_POSITIVE_5Y": (
            dict(fcf_pos_run=5),
            "Strong free cash flow generation over 5 years signals healthy business fundamentals",
        ),
        "PRO_03_DEBT_FREE": (
            dict(debt_to_equity=0.0),
            "Debt-free balance sheet provides financial flexibility and eliminates interest burden",
        ),
        "PRO_04_REVENUE_CAGR_15": (
            dict(revenue_cagr_5y=18.0),
            "Revenue growing at above 15% CAGR over 5 years reflects strong business momentum",
        ),
        "PRO_05_OPM_ABOVE_25": (
            dict(opm_latest=30.0),
            "Operating profit margin above 25% indicates strong pricing power and cost discipline",
        ),
        "PRO_06_PAT_CAGR_20": (
            dict(pat_cagr_5y=25.0),
            "Net profit compounding at above 20% over 5 years creates significant shareholder value",
        ),
        "PRO_07_ICR_OVER_10_OR_DEBT_FREE": (
            dict(interest_coverage=15.0),
            "Very high interest coverage ratio reflects negligible financial stress from debt servicing",
        ),
        "PRO_08_DIVIDEND_YIELD_FCF": (
            dict(dividend_yield=3.0, fcf_latest=50.0),
            "Consistent dividend yield above 2% backed by positive free cash flow",
        ),
        "PRO_09_EPS_CAGR_15": (
            dict(eps_cagr_5y=20.0),
            "Earnings per share growing above 15% CAGR indicates strong earnings quality and compounding",
        ),
        "PRO_10_ROE_IMPROVING_3Y": (
            dict(roe_last4=[10, 12, 14, 16]),
            "Return on equity improving for 3 consecutive years shows strengthening business quality",
        ),
        "PRO_11_OPERATING_LEVERAGE": (
            dict(revenue_cagr_5y=10.0, pat_cagr_5y=18.0),
            "Revenue growing slower than profits shows improving operating leverage and scale benefits",
        ),
        "PRO_12_ASSETS_UP_DEBT_DOWN": (
            dict(assets_change=100.0, debt_change=-20.0),
            "Growing asset base funded by internal accruals reflects self-sustaining growth",
        ),
    }
    for rid, (kw, text) in cases.items():
        out = _gen([_f(**kw)])
        hit = out[out.rule_id == rid]
        assert (
            len(hit) == 1
            and hit.iloc[0]["text"] == text
            and hit.iloc[0]["type"] == "pro"
        ), rid


def test_pro_07_also_fires_for_debt_free_zero_interest():
    assert "PRO_07_ICR_OVER_10_OR_DEBT_FREE" in _ids(
        _gen([_f(debt_free_interest=True)]), "pro"
    )


def test_each_con_rule_fires_on_its_trigger_with_the_plan_text():
    cases = {
        "CON_01_HIGH_DE_NON_FINANCIAL": (
            dict(debt_to_equity=2.5),
            "Debt-to-equity ratio of 2.50x is elevated for a non-financial company and warrants monitoring",
        ),
        "CON_02_FCF_NEGATIVE_3Y": (
            dict(fcf_neg_run=3),
            "Free cash flow negative for 3 consecutive years raises concern about cash generation quality",
        ),
        "CON_03_OPM_DECLINING_3Y": (
            dict(opm_last4=[20, 18, 15, 12]),
            "Operating margins declining for 3 consecutive years suggest pricing or cost pressure",
        ),
        "CON_04_NET_LOSS": (
            dict(net_profit_latest=-5.0),
            "Company reported a net loss in the most recent financial year",
        ),
        "CON_05_REVENUE_DECLINING_2Y": (
            dict(sales_last3=[100, 90, 80]),
            "Revenue contraction over 2 consecutive years indicates demand weakness or market share loss",
        ),
        "CON_06_ICR_BELOW_1_5": (
            dict(interest_coverage=1.0),
            "Interest coverage ratio below 1.5x indicates the company is at risk of not meeting its debt obligations",
        ),
        "CON_07_PAYOUT_OVER_100": (
            dict(payout_latest=120.0),
            "Dividend payout ratio above 100% means the company is paying dividends from reserves, which is unsustainable",
        ),
        "CON_08_DE_RISING_3Y": (
            dict(de_last4=[0.5, 0.7, 0.9, 1.2]),
            "Rising debt-to-equity ratio over 3 years suggests increasing financial leverage risk",
        ),
        "CON_09_EPS_DECLINING_3Y": (
            dict(eps_last4=[10, 9, 8, 7]),
            "Earnings per share declining for 3 consecutive years reflects deteriorating profitability",
        ),
        "CON_10_ROCE_BELOW_10": (
            dict(roce_pct=6.0),
            "Return on capital employed below 10% suggests the business is not generating sufficient returns on invested capital",
        ),
        "CON_11_NET_DEBT_OVER_3X_EBITDA": (
            dict(net_debt_ebitda=4.0),
            "Net debt exceeding 3 times EBITDA is a high leverage ratio and limits financial flexibility",
        ),
        "CON_12_REVENUE_CAGR_BELOW_5": (
            dict(revenue_cagr_5y=2.0),
            "Revenue growing at below 5% over 5 years lags inflation and suggests limited business momentum",
        ),
    }
    for rid, (kw, text) in cases.items():
        out = _gen([_f(**kw)])
        hit = out[out.rule_id == rid]
        assert (
            len(hit) == 1
            and hit.iloc[0]["text"] == text
            and hit.iloc[0]["type"] == "con"
        ), rid


def test_rules_do_not_fire_just_below_thresholds():
    out = _gen(
        [
            _f(
                roe_last3=[20, 25, 25],
                revenue_cagr_5y=15.0,
                opm_latest=25.0,
                pat_cagr_5y=20.0,
                eps_cagr_5y=15.0,
                debt_to_equity=2.0,
                roce_pct=10.0,
                net_debt_ebitda=3.0,
                interest_coverage=1.5,
                payout_latest=100.0,
                fcf_pos_run=4,
                fcf_neg_run=2,
                dividend_yield=2.0,
                fcf_latest=10.0,
            )
        ]
    )
    assert not (_ids(out, "pro") | _ids(out, "con")) & {
        "PRO_01_ROE_ABOVE_20_SUSTAINED",
        "PRO_04_REVENUE_CAGR_15",
        "PRO_05_OPM_ABOVE_25",
        "PRO_06_PAT_CAGR_20",
        "PRO_09_EPS_CAGR_15",
        "CON_01_HIGH_DE_NON_FINANCIAL",
        "CON_10_ROCE_BELOW_10",
        "CON_11_NET_DEBT_OVER_3X_EBITDA",
        "CON_06_ICR_BELOW_1_5",
        "CON_07_PAYOUT_OVER_100",
        "PRO_02_FCF_POSITIVE_5Y",
        "CON_02_FCF_NEGATIVE_3Y",
        "PRO_08_DIVIDEND_YIELD_FCF",
    }


def test_financials_skip_non_financial_rules():
    out = _gen(
        [
            _f(
                is_financial=1,
                debt_to_equity=9.0,
                roce_pct=3.0,
                fcf_pos_run=6,
                opm_latest=40.0,
            )
        ]
    )
    assert not (_ids(out, "pro") | _ids(out, "con")) & {
        "CON_01_HIGH_DE_NON_FINANCIAL",
        "CON_10_ROCE_BELOW_10",
        "PRO_02_FCF_POSITIVE_5Y",
        "PRO_05_OPM_ABOVE_25",
    }


def test_simulated_rule_is_marked():
    out = _gen([_f(dividend_yield=3.0, fcf_latest=50.0)])
    assert out[out.rule_id == "PRO_08_DIVIDEND_YIELD_FCF"]["uses_simulated_data"].iloc[
        0
    ]


def test_every_company_gets_at_least_one_pro_and_con_with_confidence_over_60():
    out = _gen([_f(), _f(company_id="Y")])  # no inputs at all -> fallbacks
    g = out.groupby(["company_id", "type"]).size().unstack(fill_value=0)
    assert (g.pro >= 1).all() and (g.con >= 1).all() and (out.confidence_pct > 60).all()


def test_output_columns_match_the_plan():
    out = _gen([_f(revenue_cagr_5y=20.0)])
    assert list(out.columns[:5]) == [
        "company_id",
        "type",
        "rule_id",
        "text",
        "confidence_pct",
    ]


# ---- database-level acceptance (AC-16)
def test_ac16_generated_coverage(conn):
    pc = pd.read_sql("SELECT * FROM pros_cons_generated", conn)
    g = pc.groupby(["company_id", "type"]).size().unstack(fill_value=0)
    assert len(g) == 92 and (g.pro >= 1).all() and (g.con >= 1).all()
    assert (pc.confidence_pct > 60).all()


def test_analysis_parsed_has_no_failures(conn):
    parsed, bad = parser.parse_analysis(pd.read_sql("SELECT * FROM analysis", conn))
    assert len(parsed) == 64 and bad.empty
