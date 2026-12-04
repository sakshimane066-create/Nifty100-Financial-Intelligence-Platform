"""GET /api/v1/health."""

import time

from fastapi import APIRouter

from src.api import deps

router = APIRouter()
STARTED = time.time()
VERSION = "1.0.0"


@router.get("/health", tags=["health"])
def health():
    """Server health: status, row counts of every table, uptime and version. 503 if the database is unavailable."""
    import sqlite3

    from fastapi import HTTPException

    path = deps.db_path()
    if not path.exists():
        raise HTTPException(status_code=503, detail="Database unavailable")
    try:
        with sqlite3.connect(path) as conn:
            tables = [
                r[0]
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
                )
            ]
            counts = {
                t: conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
                for t in tables
            }  # names come from sqlite_master, not user input
    except sqlite3.Error as exc:
        raise HTTPException(status_code=503, detail=f"Database error: {exc}") from exc
    return {
        "status": "ok",
        "db_row_counts": counts,
        "uptime_seconds": round(time.time() - STARTED, 1),
        "version": VERSION,
    }
