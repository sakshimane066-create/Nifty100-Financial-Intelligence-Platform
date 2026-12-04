import numpy as np
import pandas as pd

from src.analytics.roce_notes import roce_notes


def test_flags_cover_every_case():
    d = pd.DataFrame(
        {
            "company_id": list("ABCDEFG"),
            "fy": 2024,
            "broad_sector": ["IT"] * 3 + ["Financials", "IT", "IT", "IT"],
            "is_financial": [0, 0, 0, 1, 0, 0, 0],
            "bs_scale_suspect": [0, 0, 0, 0, 1, 0, 0],
            "roce_pct": [30.0, 20.0, 40.0, 5.0, np.nan, np.nan, 25.0],
            "roce_source_pct": [31.0, 21.0, 10.0, 6.0, 15.0, 12.0, np.nan],
        }
    )
    out = roce_notes(d).set_index("company_id")
    assert out.loc["A", "flag"] == "OK" and out.loc["B", "flag"] == "OK"
    assert (
        out.loc["C", "flag"] == "DIVERGES_FROM_SOURCE"
        and out.loc["D", "flag"] == "FINANCIAL_NOT_MEANINGFUL"
    )
    assert (
        out.loc["E", "flag"] == "BS_SCALE_SUSPECT"
        and out.loc["F", "flag"] == "NO_ENGINE_VALUE"
        and out.loc["G", "flag"] == "NO_SOURCE_VALUE"
    )
    assert (
        out.loc["A", "sector_median_roce_pct"] == 27.5
        and out.loc["A", "roce_vs_sector_ratio"] > 1
    )  # median of the non-financial IT values 30, 20, 40, 25


def test_real_file_has_all_92_companies(conn):
    from pathlib import Path

    f = Path(__file__).resolve().parents[2] / "output" / "sector_roce_notes.csv"
    if not f.exists():
        import pytest

        pytest.skip("run python -m src.pipeline first")
    assert len(pd.read_csv(f)) == 92
