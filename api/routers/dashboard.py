"""
Dashboard router: snapshot endpoint and WebSocket for live updates.
"""

import asyncio
import json
import os
import re

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect

from api.schemas import DashboardSnapshot, RiskState

router = APIRouter(prefix="/api", tags=["dashboard"])

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _read_ib_prices() -> dict:
    path = os.path.join(PROJECT_ROOT, "ib_prices.json")
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def _parse_risk_from_logs(lines: list[str]) -> RiskState:
    """Extract latest risk state by parsing log lines in reverse."""
    risk = RiskState()

    pnl_pattern = re.compile(r"Daily total: ([+-]?\d+\.?\d*)")
    trade_pattern = re.compile(r"Trade #(\d+) recorded")
    pos_open_pattern = re.compile(r"Position opened:.+Open: (\d+)/(\d+)")
    pos_close_pattern = re.compile(r"Position closed:.+Open: (\d+)/(\d+)")
    limit_patterns = {
        "max_daily_loss": re.compile(r"max dollars lost.*?(\d+\.?\d*)"),
        "max_daily_trades": re.compile(r"Daily trade cap.*?(\d+)"),
    }

    found_pnl = found_trades = found_positions = False

    for line in reversed(lines):
        if not found_pnl:
            m = pnl_pattern.search(line)
            if m:
                risk.daily_pnl = float(m.group(1))
                found_pnl = True

        if not found_trades:
            m = trade_pattern.search(line)
            if m:
                risk.trade_count = int(m.group(1))
                found_trades = True

        if not found_positions:
            m = pos_open_pattern.search(line) or pos_close_pattern.search(line)
            if m:
                risk.open_positions = int(m.group(1))
                risk.max_open_positions = int(m.group(2))
                found_positions = True

        if found_pnl and found_trades and found_positions:
            break

    # Read limits from config values in .env (already loaded by config module)
    try:
        import config
        risk.max_daily_loss = config.MAX_DAILY_LOSS
        risk.max_daily_trades = config.MAX_DAILY_TRADES
        risk.max_open_positions = config.MAX_OPEN_POSITIONS
    except Exception:
        pass

    return risk


def _get_snapshot(pm) -> dict:
    """Build a full dashboard snapshot."""
    processes = pm.status_all()
    log_lines = pm.tail_logs("bot", 200)
    risk = _parse_risk_from_logs(log_lines)
    ib_prices = _read_ib_prices()

    return DashboardSnapshot(
        processes=processes,
        risk=risk,
        ib_prices=ib_prices,
        recent_logs=log_lines[-20:],
    ).model_dump()


@router.get("/status", response_model=DashboardSnapshot)
async def dashboard_status(request: Request):
    return _get_snapshot(request.app.state.pm)


@router.websocket("/ws/dashboard")
async def ws_dashboard(websocket: WebSocket):
    await websocket.accept()
    pm = websocket.app.state.pm

    try:
        while True:
            snapshot = _get_snapshot(pm)
            await websocket.send_json(snapshot)
            await asyncio.sleep(2)
    except WebSocketDisconnect:
        pass
    except Exception:
        try:
            await websocket.close()
        except Exception:
            pass
