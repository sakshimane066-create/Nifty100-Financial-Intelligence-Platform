"""Manual load test (plan D43): real uvicorn server, N concurrent screener queries.  Run: python tests/api/load_test.py"""

import concurrent.futures as cf
import statistics
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
PORT = 8765
URL = f"http://127.0.0.1:{PORT}/api/v1"


def wait_ready(timeout: float = 20.0) -> None:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if httpx.get(f"{URL}/health", timeout=1).status_code == 200:
                return
        except httpx.HTTPError:
            time.sleep(0.3)
    raise SystemExit("server did not start")


def one(i: int) -> tuple[float, int, int]:
    params = [
        {"min_roe": 15, "max_de": 1},
        {"min_roe": 10},
        {"min_pat_cagr_5yr": 15, "max_pe": 40},
        {"sector": "Financials"},
        {},
    ][i % 5]
    t0 = time.perf_counter()
    r = httpx.get(f"{URL}/screener", params=params, timeout=30)
    return time.perf_counter() - t0, r.status_code, len(r.json())


if __name__ == "__main__":
    srv = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "src.api.main:app",
            "--port",
            str(PORT),
            "--log-level",
            "warning",
        ],
        cwd=ROOT,
    )
    try:
        wait_ready()
        one(0)  # warm-up
        for workers, total in ((1, 20), (10, 100)):
            t0 = time.perf_counter()
            with cf.ThreadPoolExecutor(workers) as ex:
                res = list(ex.map(one, range(total)))
            wall = time.perf_counter() - t0
            lat = sorted(r[0] for r in res)
            ok = sum(r[1] == 200 for r in res)
            print(
                f"{workers:2d} concurrent x {total:3d} requests: {ok}/{total} OK | wall {wall:5.2f}s | {total / wall:5.1f} req/s | "
                f"p50 {statistics.median(lat) * 1000:6.0f} ms | p95 {lat[int(.95 * len(lat)) - 1] * 1000:6.0f} ms | max {lat[-1] * 1000:6.0f} ms"
            )
        for path in (
            "/health",
            "/companies",
            "/companies/TCS",
            "/sectors",
            "/portfolio/stats",
            "/peers/IT%20Services",
        ):
            t0 = time.perf_counter()
            r = httpx.get(URL + path)
            print(
                f"GET {path:24s} {r.status_code} {(time.perf_counter() - t0) * 1000:6.0f} ms"
            )
    finally:
        srv.terminate()
