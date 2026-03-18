"""
Pydantic models for API request/response types.
"""

from __future__ import annotations

from pydantic import BaseModel


# ── Pipeline ────────────────────────────────────────────────────────────

class ProcessStatus(BaseModel):
    name: str
    label: str | None = None
    running: bool
    pid: int | None = None
    uptime_seconds: float = 0
    error: str | None = None


class ActionResult(BaseModel):
    ok: bool
    pid: int | None = None
    error: str | None = None


class LogResponse(BaseModel):
    lines: list[str]


# ── Settings ────────────────────────────────────────────────────────────

class SettingsResponse(BaseModel):
    sections: dict[str, dict[str, str]]


class SettingsUpdate(BaseModel):
    values: dict[str, str]


# ── Levels ──────────────────────────────────────────────────────────────

class LevelEntry(BaseModel):
    ticker: str
    levels: str = ""
    holdPrice: str = ""


class LevelsResponse(BaseModel):
    entries: list[LevelEntry]


# ── Dashboard ──────────────────────────────────────────────────────────

class RiskState(BaseModel):
    daily_pnl: float = 0.0
    max_daily_loss: float = 500.0
    trade_count: int = 0
    max_daily_trades: int = 20
    open_positions: int = 0
    max_open_positions: int = 5


class DashboardSnapshot(BaseModel):
    processes: list[ProcessStatus]
    risk: RiskState
    ib_prices: dict
    recent_logs: list[str]
