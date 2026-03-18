"""Tests for config module."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("TRADING_ENV", "SIMULATE")

import config


class TestConfigDefaults:
    def test_moomoo_host(self):
        assert config.MOOMOO_HOST == "127.0.0.1"

    def test_moomoo_port(self):
        assert config.MOOMOO_PORT == 11111

    def test_trading_env(self):
        assert config.TRADING_ENV in ("SIMULATE", "REAL")

    def test_profit_target(self):
        assert 0 < config.PROFIT_TARGET_PCT < 1

    def test_stop_loss(self):
        assert 0 < config.STOP_LOSS_PCT < 1

    def test_risk_limits_positive(self):
        assert config.MAX_DAILY_LOSS > 0
        assert config.MAX_OPEN_POSITIONS > 0
        assert config.MAX_DAILY_TRADES > 0
        assert config.MAX_POSITION_SIZE > 0

    def test_poll_seconds(self):
        assert config.POLL_SECONDS >= 1

    def test_ib_port(self):
        assert config.IB_PORT > 0
