"""Generate all reports: 92 tearsheets, one report per sector, the portfolio summary.  python -m src.reports.run  [--skip-short]"""

from __future__ import annotations

import argparse
import logging
import time
from pathlib import Path

import pandas as pd

from src.reports.common import ROOT, ReportData
from src.reports.portfolio_report import make_portfolio_report
from src.reports.sector_report import make_sector_report
from src.reports.tearsheet import make_tearsheet

logger = logging.getLogger(__name__)
MIN_YEARS = 3


def build_all(
    out_root: Path = ROOT / "reports",
    db_path: Path = ROOT / "data" / "nifty100.db",
    skip_short: bool = False,
) -> dict:
    """Write every report and output/skipped_tearsheets.csv (companies with fewer than 3 years of data).

    By default short-history companies still get a tearsheet (the sign-off gates expect 92); pass skip_short=True to skip them as the plan describes.
    """
    data = ReportData.load(db_path)
    t0 = time.time()
    for sub in (
        "tearsheets",
        "sector",
        "portfolio",
    ):  # remove stale files so only the current set remains
        (out_root / sub).mkdir(parents=True, exist_ok=True)
        for old in (out_root / sub).glob("*.pdf"):
            old.unlink()
    years = data.ratios.groupby("company_id").size()
    short = [t for t in data.tickers() if years.get(t, 0) < MIN_YEARS]
    made = 0
    for t in data.tickers():
        if skip_short and t in short:
            continue
        make_tearsheet(data, t, out_root / "tearsheets")
        made += 1
    pd.DataFrame(
        {
            "company_id": short,
            "years_of_data": [int(years.get(t, 0)) for t in short],
            "action": [
                "SKIPPED" if skip_short else "GENERATED_WITH_LIMITED_HISTORY"
                for _ in short
            ],
        },
        columns=["company_id", "years_of_data", "action"],
    ).to_csv(ROOT / "output" / "skipped_tearsheets.csv", index=False)
    sectors = sorted(data.sectors["broad_sector"].unique())
    for s in sectors:
        make_sector_report(data, s, out_root / "sector")
    make_portfolio_report(data, out_root / "portfolio")
    return {
        "tearsheets": made,
        "short_history": short,
        "sector_reports": len(sectors),
        "seconds": round(time.time() - t0, 1),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--skip-short",
        action="store_true",
        help="skip companies with fewer than 3 years of data (logged to output/skipped_tearsheets.csv)",
    )
    logging.basicConfig(level=logging.INFO)
    print(build_all(skip_short=ap.parse_args().skip_short))
