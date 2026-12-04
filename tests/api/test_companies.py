import pytest

B = "/api/v1"


def test_companies_returns_92(client):
    d = client.get(f"{B}/companies").json()
    assert len(d) == 92 and {
        "id",
        "company_name",
        "broad_sector",
        "sub_sector",
        "roe_pct",
        "roce_pct",
    } <= set(d[0])


def test_companies_filters_and_search(client):
    it = client.get(
        f"{B}/companies", params={"sector": "Information Technology"}
    ).json()
    assert 0 < len(it) < 92 and all(
        c["broad_sector"] == "Information Technology" for c in it
    )
    assert [
        c["id"]
        for c in client.get(f"{B}/companies", params={"search": "tata consult"}).json()
    ] == ["TCS"]
    assert (
        client.get(f"{B}/companies", params={"sector": "Nonsense"}).status_code == 400
    )
    assert (
        client.get(f"{B}/companies", params={"market_cap_category": "Tiny"}).status_code
        == 400
    )


def test_invalid_ticker_404_everywhere(client):
    for path in [
        "",
        "/pl",
        "/bs",
        "/cashflow",
        "/ratios",
        "/documents",
        "/tearsheet",
        "/peers/compare",
    ]:
        assert client.get(f"{B}/companies/INVALID{path}").status_code == 404, path
    assert client.get(f"{B}/market-cap/INVALID").status_code == 404


def test_ticker_is_case_insensitive(client):
    assert client.get(f"{B}/companies/tcs").json()["id"] == "TCS"


def test_company_profile_content(client):
    d = client.get(f"{B}/companies/TCS").json()
    assert (
        d["company_name"].startswith("Tata Consultancy")
        and d["broad_sector"] == "Information Technology"
    )
    assert (
        d["kpis"]["return_on_equity_pct"] > 30
        and d["pros"]
        and d["cons"]
        and "IT Services" in d["peer_groups"]
    )


def test_company_profile_year_and_bad_year(client):
    assert (
        client.get(f"{B}/companies/TCS", params={"year": "2022"}).json()["kpis"]["fy"]
        == 2022
    )
    assert client.get(f"{B}/companies/TCS", params={"year": "1999"}).status_code == 404
    assert client.get(f"{B}/companies/TCS", params={"year": "abc"}).status_code == 400


@pytest.mark.parametrize("path", ["pl", "bs", "cashflow"])
def test_time_series_endpoints_and_year_filters(client, path):
    allrows = client.get(f"{B}/companies/TCS/{path}").json()
    some = client.get(
        f"{B}/companies/TCS/{path}", params={"from_year": "2020-03", "to_year": "2022"}
    ).json()
    assert (
        len(allrows) >= 10
        and 0 < len(some) < len(allrows)
        and all(2020 <= r["fy"] <= 2022 for r in some)
    )
    assert (
        client.get(
            f"{B}/companies/TCS/{path}", params={"from_year": "2023", "to_year": "2020"}
        ).status_code
        == 400
    )


def test_sbin_has_no_balance_sheet_but_is_not_an_error(client):
    assert client.get(f"{B}/companies/SBIN/bs").json() == []


def test_ratios_ac12_at_least_10_years_and_14_kpis(client):
    rows = client.get(f"{B}/companies/TCS/ratios").json()
    assert len(rows) >= 10
    for k in [
        "net_profit_margin_pct",
        "operating_profit_margin_pct",
        "return_on_equity_pct",
        "debt_to_equity",
        "interest_coverage",
        "asset_turnover",
        "free_cash_flow_cr",
        "capex_cr",
        "earnings_per_share",
        "book_value_per_share",
        "dividend_payout_ratio_pct",
        "total_debt_cr",
        "cash_from_operations_cr",
    ]:
        assert k in rows[0]
    assert (
        len(client.get(f"{B}/companies/TCS/ratios", params={"year": "2024"}).json())
        == 1
    )


def test_json_has_no_nan(client):
    assert "NaN" not in client.get(f"{B}/companies/INDIGO/ratios").text


def test_documents(client):
    d = client.get(f"{B}/companies/TCS/documents").json()
    assert (
        len(d) >= 10
        and all(isinstance(r["is_url_valid"], bool) for r in d)
        and d[0]["year"] >= d[-1]["year"]
    )
    assert all(
        r["year"] >= 2022
        for r in client.get(
            f"{B}/companies/TCS/documents", params={"from_year": "2022"}
        ).json()
    )


def test_tearsheet_pdf_download(client):
    from pathlib import Path

    if not (
        Path(__file__).resolve().parents[2]
        / "reports"
        / "tearsheets"
        / "TCS_tearsheet.pdf"
    ).exists():
        pytest.skip("run python -m src.reports.run first")
    r = client.get(f"{B}/companies/TCS/tearsheet")
    assert (
        r.status_code == 200
        and r.headers["content-type"] == "application/pdf"
        and r.content[:4] == b"%PDF"
    )


def test_sql_injection_attempt_is_harmless(client):
    assert client.get(f"{B}/companies/TCS'; DROP TABLE companies;--").status_code == 404
    assert (
        client.get(
            f"{B}/companies", params={"search": "'; DROP TABLE companies;--"}
        ).json()
        == []
    )
    assert client.get(f"{B}/health").json()["db_row_counts"]["companies"] == 92
