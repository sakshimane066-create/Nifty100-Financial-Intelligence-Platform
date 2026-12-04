"""Nifty 100 Financial Intelligence REST API.   Run:  uvicorn src.api.main:app --port 8000   (docs at /docs)"""

import logging
import time

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.api.routers import (
    companies,
    documents,
    health,
    peers,
    portfolio,
    reports,
    screener,
    sectors,
    valuation,
)

logger = logging.getLogger("nifty100.api")

app = FastAPI(
    title="Nifty 100 Financial Intelligence API",
    version=health.VERSION,
    description=(
        "Read-only JSON API over the Nifty 100 analytics database. "
        "Market data (P/E, market cap) is SIMULATED. Figures in Rs Crore unless stated."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log method, path, status and duration of every request."""
    start = time.perf_counter()
    response = await call_next(request)
    ms = (time.perf_counter() - start) * 1000
    logger.info(
        "%s %s -> %s (%.1f ms)",
        request.method,
        request.url.path,
        response.status_code,
        ms,
    )
    return response


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, exc: RequestValidationError) -> JSONResponse:
    """Invalid query / path parameters are reported as 400 Bad Request (not FastAPI's default 422)."""
    msgs = [
        f"{'.'.join(str(p) for p in e['loc'][1:])}: {e['msg']}" for e in exc.errors()
    ]
    return JSONResponse(status_code=400, content={"detail": "; ".join(msgs)})


for r in (
    health.router,
    companies.router,
    documents.router,
    screener.router,
    sectors.router,
    portfolio.router,
    peers.router,
    valuation.router,
    reports.router,
):
    app.include_router(r, prefix="/api/v1")
