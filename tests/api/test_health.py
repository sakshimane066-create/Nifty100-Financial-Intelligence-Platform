B = "/api/v1"


def test_health_200_and_row_counts(client):
    r = client.get(f"{B}/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    counts = r.json()["db_row_counts"]
    for t in [
        "companies",
        "profitandloss",
        "balancesheet",
        "cashflow",
        "analysis",
        "documents",
        "prosandcons",
        "sectors",
        "market_cap",
        "stock_prices",
    ]:
        assert t in counts and counts[t] > 0
    assert (
        counts["companies"] == 92
        and r.json()["uptime_seconds"] >= 0
        and r.json()["version"]
    )


def test_health_503_when_database_missing(client, monkeypatch, tmp_path):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "nope.db"))
    assert client.get(f"{B}/health").status_code == 503
    assert client.get(f"{B}/companies").status_code == 503


def test_openapi_documents_16_endpoints(client):
    spec = client.get("/openapi.json").json()
    assert sum(len(v) for v in spec["paths"].values()) == 16
    assert client.get("/docs").status_code == 200


def test_cors_and_request_logging_middleware(client, caplog):
    """CORS header is sent for cross-origin calls and every request is logged."""
    import logging

    with caplog.at_level(logging.INFO, logger="nifty100.api"):
        r = client.get(f"{B}/health", headers={"Origin": "http://localhost:8501"})
    assert r.status_code == 200
    assert r.headers.get("access-control-allow-origin") == "*"
    assert any("/api/v1/health" in m and "200" in m for m in caplog.messages)
