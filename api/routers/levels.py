"""
Levels router: CRUD for levels.json ticker entries.
"""

import fcntl
import json
import os
import subprocess
import sys

from fastapi import APIRouter, HTTPException

from api.schemas import LevelEntry, LevelsResponse

router = APIRouter(prefix="/api/levels", tags=["levels"])

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LEVELS_FILE = os.path.join(PROJECT_ROOT, "levels.json")


def _read_levels() -> list[dict]:
    if not os.path.exists(LEVELS_FILE):
        return []
    with open(LEVELS_FILE, "r", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_SH)
        try:
            return json.load(f)
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def _write_levels(entries: list[dict]) -> None:
    with open(LEVELS_FILE, "w", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            json.dump(entries, f, indent=2)
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


@router.get("", response_model=LevelsResponse)
async def get_levels():
    return {"entries": _read_levels()}


@router.post("", response_model=LevelEntry)
async def add_level(entry: LevelEntry):
    entries = _read_levels()
    # Check for duplicate
    for e in entries:
        if e["ticker"].upper() == entry.ticker.upper():
            raise HTTPException(status_code=409, detail=f"Ticker {entry.ticker} already exists")

    new = {"ticker": entry.ticker.upper(), "levels": entry.levels, "holdPrice": entry.holdPrice}
    entries.append(new)
    _write_levels(entries)
    return new


@router.put("/{ticker}", response_model=LevelEntry)
async def update_level(ticker: str, entry: LevelEntry):
    entries = _read_levels()
    for i, e in enumerate(entries):
        if e["ticker"].upper() == ticker.upper():
            entries[i] = {"ticker": entry.ticker.upper(), "levels": entry.levels, "holdPrice": entry.holdPrice}
            _write_levels(entries)
            return entries[i]
    raise HTTPException(status_code=404, detail=f"Ticker {ticker} not found")


@router.delete("/{ticker}")
async def delete_level(ticker: str):
    entries = _read_levels()
    new_entries = [e for e in entries if e["ticker"].upper() != ticker.upper()]
    if len(new_entries) == len(entries):
        raise HTTPException(status_code=404, detail=f"Ticker {ticker} not found")
    _write_levels(new_entries)
    return {"ok": True, "deleted": ticker.upper()}


@router.post("/run-pipeline")
async def run_pipeline():
    """Run scrape → parse → filter pipeline as subprocess."""
    scrape_dir = os.path.join(PROJECT_ROOT, "scrape")
    steps = [
        [sys.executable, os.path.join(scrape_dir, "parse_tickers.py")],
        [sys.executable, os.path.join(scrape_dir, "filter_levels.py")],
    ]
    outputs = []
    for cmd in steps:
        try:
            result = subprocess.run(
                cmd, cwd=scrape_dir, capture_output=True, text=True, timeout=30,
            )
            outputs.append({
                "cmd": os.path.basename(cmd[1]),
                "returncode": result.returncode,
                "stdout": result.stdout[-500:] if result.stdout else "",
                "stderr": result.stderr[-500:] if result.stderr else "",
            })
            if result.returncode != 0:
                break
        except subprocess.TimeoutExpired:
            outputs.append({"cmd": os.path.basename(cmd[1]), "error": "Timeout"})
            break

    return {"ok": all(o.get("returncode") == 0 for o in outputs), "steps": outputs}
