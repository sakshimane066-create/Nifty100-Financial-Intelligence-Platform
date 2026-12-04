"""Tearsheet PDF download."""

import sqlite3

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from src.api.deps import ROOT, get_db, require_company

router = APIRouter(tags=["reports"])


@router.get("/companies/{ticker}/tearsheet")
def tearsheet(ticker: str, db: sqlite3.Connection = Depends(get_db)):
    """Pre-generated 2-page tearsheet PDF (run `python -m src.reports.run` to create it)."""
    t = require_company(db, ticker)
    path = (
        ROOT
        / "reports"
        / "tearsheets"
        / f"{t.replace('&', '_').replace('/', '_')}_tearsheet.pdf"
    )
    if not path.exists():
        raise HTTPException(
            status_code=404, detail=f"Tearsheet for {t} has not been generated yet"
        )
    return FileResponse(path, media_type="application/pdf", filename=path.name)
