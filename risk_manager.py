"""
Risk management: enforces daily loss limits, position limits, and trade caps.
"""

from __future__ import annotations

import config
from logger import get_logger

log = get_logger("risk")


class RiskManager:
    """Tracks intra-session risk metrics and enforces limits."""

    def __init__(self) -> None:
        self.daily_pnl: float = 0.0
        self.trade_count: int = 0
        self.open_positions: set[str] = set()

    # ── Checks ──────────────────────────────────────────────────────────

    def can_trade(self) -> bool:
        """Return True if all risk limits allow another trade."""
        if self.daily_pnl <= -config.MAX_DAILY_LOSS:
            log.warning(f"Daily loss limit hit: ${self.daily_pnl:.2f} <= -${config.MAX_DAILY_LOSS:.2f}")
            return False

        if self.trade_count >= config.MAX_DAILY_TRADES:
            log.warning(f"Daily trade cap hit: {self.trade_count} >= {config.MAX_DAILY_TRADES}")
            return False

        if len(self.open_positions) >= config.MAX_OPEN_POSITIONS:
            log.warning(f"Max open positions hit: {len(self.open_positions)} >= {config.MAX_OPEN_POSITIONS}")
            return False

        return True

    def check_position_size(self, qty: int) -> bool:
        """Return True if the requested quantity is within limits."""
        if qty > config.MAX_POSITION_SIZE:
            log.warning(f"Position size {qty} exceeds max {config.MAX_POSITION_SIZE}")
            return False
        return True

    # ── State updates ───────────────────────────────────────────────────

    def record_trade(self) -> None:
        """Increment the daily trade counter."""
        self.trade_count += 1
        log.info(f"Trade #{self.trade_count} recorded (limit: {config.MAX_DAILY_TRADES})")

    def record_pnl(self, pnl: float) -> None:
        """Add realized P&L to the daily total."""
        self.daily_pnl += pnl
        log.info(f"P&L update: {'+' if pnl >= 0 else ''}{pnl:.2f} | Daily total: {'+' if self.daily_pnl >= 0 else ''}{self.daily_pnl:.2f}")

    def add_position(self, ticker: str) -> None:
        """Track a new open position."""
        self.open_positions.add(ticker)
        log.info(f"Position opened: {ticker} | Open: {len(self.open_positions)}/{config.MAX_OPEN_POSITIONS}")

    def remove_position(self, ticker: str) -> None:
        """Remove a closed position."""
        self.open_positions.discard(ticker)
        log.info(f"Position closed: {ticker} | Open: {len(self.open_positions)}/{config.MAX_OPEN_POSITIONS}")

    # ── Summary ─────────────────────────────────────────────────────────

    def summary(self) -> None:
        """Log end-of-session summary."""
        log.info("=" * 50)
        log.info("SESSION SUMMARY")
        log.info(f"  Trades:         {self.trade_count}")
        log.info(f"  Daily P&L:      {'+' if self.daily_pnl >= 0 else ''}{self.daily_pnl:.2f}")
        log.info(f"  Open positions: {len(self.open_positions)}")
        if self.open_positions:
            log.info(f"  Tickers:        {', '.join(sorted(self.open_positions))}")
        log.info("=" * 50)
