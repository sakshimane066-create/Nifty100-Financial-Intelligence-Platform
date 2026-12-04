# Performance notes (Sprint 6, D43)

Measured in the build sandbox (single uvicorn worker, SQLite on local disk, 92 companies). Re-run on your own machine: `python tests/api/load_test.py`.

## API under load (10 concurrent users, screener queries)
| Scenario | Requests | OK | Throughput | p50 | p95 | max |
|---|---|---|---|---|---|---|
| 1 user, 20 requests (before cache) | 20 | 20 | 16 req/s | 61 ms | 68 ms | 76 ms |
| 10 users, 100 requests (before cache) | 100 | 100 | 15 req/s | 621 ms | 907 ms | 1118 ms |
| 1 user, 20 requests (after cache) | 20 | 20 | 32 req/s | 31 ms | 37 ms | 38 ms |
| 10 users, 100 requests (after cache) | 100 | 100 | 32 req/s | 306 ms | 371 ms | 469 ms |
Other endpoints (single request): /health 23 ms, /companies 27 ms, /companies/TCS 28 ms, /sectors 39 ms, /portfolio/stats 35 ms, /peers/IT Services 30 ms.

## Findings and fixes
1. **Thread-safety bug found by the load test.** FastAPI runs a request's dependency and its endpoint on different worker threads; a SQLite connection created in one and used in the other raised
   `ProgrammingError`. Unit tests with TestClient did not show it. Fix: one connection per request opened with `check_same_thread=False`.
2. **Screener bottleneck.** Every request rebuilt the universe and composite score (pandas). The result is now cached in memory per database version (file modification time), which halves latency and
   doubles throughput. The cache is invalidated automatically after `python -m src.pipeline`.
3. Remaining cost under 10 users is Python's single-process CPU limit; for more concurrency run several workers (`uvicorn ... --workers 4`).

## Dashboard
Company Profile server render 0.2-0.6 s cold, 0.04-0.09 s cached (5 tickers, `tests/dashboard/measure_profile_load.py`). Browser paint and the first favicon download are extra.
