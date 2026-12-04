from src.screener.engine import (
    apply_filters,
    composite_score,
    load_config,
    load_universe,
)

B = "/api/v1"


def test_screener_filters_hold_and_are_ranked(client):
    d = client.get(f"{B}/screener", params={"min_roe": 15, "max_de": 1}).json()
    assert d and all(r["return_on_equity_pct"] >= 15 for r in d)
    scores = [r["composite_score"] for r in d]
    assert scores == sorted(scores, reverse=True) and {
        "ticker",
        "name",
        "sector",
    } <= set(d[0])


def test_screener_matches_module3_ac13(client, conn):
    cfg = load_config()
    u = load_universe(conn)
    u["composite_score"] = composite_score(u, cfg)
    expected = set(apply_filters(u, {"min_roe": 15, "max_de": 1.0}, cfg)["company_id"])
    got = {
        r["ticker"]
        for r in client.get(
            f"{B}/screener", params={"min_roe": 15, "max_de": 1, "limit": 500}
        ).json()
    }
    assert got == expected


def test_screener_bad_params_return_400(client):
    for bad in (
        {"min_roe": "abc"},
        {"max_de": -1},
        {"max_pe": 0},
        {"sector": "Nope"},
        {"limit": 0},
    ):
        assert client.get(f"{B}/screener", params=bad).status_code == 400, bad


def test_screener_sector_filter_and_alias(client):
    d = client.get(f"{B}/screener", params={"sector": "Information Technology"}).json()
    assert d and all(r["sector"] == "Information Technology" for r in d)
    a = client.get(f"{B}/screener", params={"min_cagr": 10}).json()
    b = client.get(f"{B}/screener", params={"min_rev_cagr_5yr": 10}).json()
    assert a == b
