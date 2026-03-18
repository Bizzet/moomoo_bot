"""Tests for risk_manager module."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("TRADING_ENV", "SIMULATE")


class TestRiskManager:
    def _make(self):
        import config
        from risk_manager import RiskManager
        # Use small limits for testing
        config.MAX_DAILY_LOSS = 100.0
        config.MAX_OPEN_POSITIONS = 2
        config.MAX_DAILY_TRADES = 3
        config.MAX_POSITION_SIZE = 10
        return RiskManager()

    def test_can_trade_initially(self):
        rm = self._make()
        assert rm.can_trade() is True

    def test_daily_loss_limit(self):
        rm = self._make()
        rm.record_pnl(-100.0)
        assert rm.can_trade() is False

    def test_trade_count_limit(self):
        rm = self._make()
        for _ in range(3):
            rm.record_trade()
        assert rm.can_trade() is False

    def test_position_limit(self):
        rm = self._make()
        rm.add_position("AAPL")
        rm.add_position("TSLA")
        assert rm.can_trade() is False

    def test_position_remove_reopens(self):
        rm = self._make()
        rm.add_position("AAPL")
        rm.add_position("TSLA")
        assert rm.can_trade() is False
        rm.remove_position("AAPL")
        assert rm.can_trade() is True

    def test_check_position_size(self):
        rm = self._make()
        assert rm.check_position_size(5) is True
        assert rm.check_position_size(10) is True
        assert rm.check_position_size(11) is False

    def test_pnl_accumulates(self):
        rm = self._make()
        rm.record_pnl(50.0)
        rm.record_pnl(-30.0)
        assert rm.daily_pnl == pytest.approx(20.0)

    def test_summary_does_not_raise(self):
        rm = self._make()
        rm.record_trade()
        rm.record_pnl(10.0)
        rm.add_position("SPY")
        rm.summary()  # should not raise
