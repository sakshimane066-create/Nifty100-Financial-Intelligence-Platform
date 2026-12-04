B = "/api/v1"


def test_sectors_list_and_companies(client):
    s = client.get(f"{B}/sectors").json()
    assert (
        len(s) == 10
        and sum(x["company_count"] for x in s) == 92
        and {"sector_name", "median_roe", "median_pe", "median_de"} <= set(s[0])
    )
    c = client.get(f"{B}/sectors/information technology/companies").json()
    assert {r["company_id"] for r in c} >= {"TCS", "INFY"} and len(c[0]) <= 10
    assert client.get(f"{B}/sectors/Nonsense/companies").status_code == 404


def test_peer_group_and_compare(client):
    g = client.get(f"{B}/peers/IT Services").json()
    assert {r["ticker"] for r in g} >= {"TCS", "INFY"} and len(
        g[0]["percentile_ranks"]
    ) == 10
    assert sum(r["is_benchmark"] for r in g) == 1
    c = client.get(f"{B}/companies/TCS/peers/compare").json()
    assert (
        len(c["axes"]) == 8
        and set(c["company"]) == set(c["axes"])
        and c["benchmark"]["ticker"] == "TCS"
    )
    assert client.get(f"{B}/peers/Nonsense").status_code == 404


def test_company_without_peer_group_is_handled_gracefully(client):
    r = client.get(f"{B}/companies/ZZZ_NOT_REAL/peers/compare")
    assert r.status_code == 404
    r = client.get(f"{B}/companies/NAUKRI/peers/compare")  # in no peer group
    assert r.status_code == 404 and "No peer group" in r.json()["detail"]


def test_all_11_peer_groups_respond(client, conn):
    import pandas as pd

    for g in pd.read_sql("SELECT DISTINCT peer_group_name FROM peer_groups", conn)[
        "peer_group_name"
    ]:
        assert client.get(f"{B}/peers/{g}").status_code == 200, g


def test_market_cap_is_labelled_simulated(client):
    d = client.get(f"{B}/market-cap/TCS").json()
    assert (
        len(d) == 6
        and all(r["is_simulated"] for r in d)
        and {
            "year",
            "market_cap_crore",
            "pe_ratio",
            "pb_ratio",
            "ev_ebitda",
            "div_yield",
        }
        <= set(d[0])
    )
    assert (
        len(client.get(f"{B}/market-cap/TCS", params={"from_year": "2023"}).json()) == 2
    )


def test_portfolio_stats(client):
    s = client.get(f"{B}/portfolio/stats").json()
    assert len(s) == 10 and all(
        r["P10"] <= r["P50"] <= r["P90"] for r in s if r["P10"] is not None
    )
    assert (
        client.get(f"{B}/portfolio/stats", params={"year": "1990"}).status_code == 404
    )
