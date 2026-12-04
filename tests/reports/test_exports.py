from pathlib import Path

import pytest
from openpyxl import load_workbook

from src.reports import exports

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def built(conn, tmp_path_factory):
    d = tmp_path_factory.mktemp("exp")
    db = ROOT / "data" / "nifty100.db"
    counts = exports.screener_output(db, d / "s.xlsx")
    sheets = exports.peer_comparison(db, d / "p.xlsx")
    pngs = exports.radar_charts(db, d / "radar")
    return d, counts, sheets, pngs


def test_screener_output_has_six_preset_sheets_and_20_plus_kpis(built):
    d, counts, _, _ = built
    wb = load_workbook(d / "s.xlsx")
    assert wb.sheetnames[0] == "Summary" and len(wb.sheetnames) == 7
    for name in wb.sheetnames[1:]:
        ws = wb[name]
        assert (
            ws.max_column - 5 >= 20 and ws.freeze_panes == "D2"
        )  # >= 20 KPI columns after rank / ticker / name / sector / score
        assert ws["B1"].value == "Ticker" and ws["A1"].fill.fgColor.rgb.endswith(
            "1F3864"
        )
    assert counts["Quality Compounder"] >= 10  # AC-07 band


def test_screener_cells_are_colour_coded(built):
    d, *_ = built
    ws = load_workbook(d / "s.xlsx")["Quality Compounder"]
    fills = {ws.cell(row=2, column=j).fill.fgColor.rgb for j in range(6, 20)}
    assert fills & {"00C6E0B4", "00FFF2CC", "00F8CBAD"}


def test_peer_comparison_one_sheet_per_group_with_20_metrics(built):
    d, _, sheets, _ = built
    wb = load_workbook(d / "p.xlsx")
    assert sheets == 11 and len(wb.sheetnames) == 11
    ws = wb["IT Services"]
    assert (
        ws.max_column >= 23 and ws["A2"].value == "TCS" and ws["C2"].value == "Yes"
    )  # benchmark first
    assert ws.cell(row=2, column=14).fill.fgColor.rgb not in (None, "00000000")


def test_radar_charts_one_per_company(built, conn):
    d, _, _, n = built
    files = list((d / "radar").glob("*_radar.png"))
    assert n == 92 and len(files) == 92 and all(f.stat().st_size > 8000 for f in files)
    assert (d / "radar" / "M_M_radar.png").exists()  # '&' is sanitised in file names
