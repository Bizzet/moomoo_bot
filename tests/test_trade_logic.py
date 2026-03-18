"""Tests for trade_moomoo helper functions.

Mocks the moomoo SDK since it requires OpenD to be running.
"""

import json
import os
import sys
from unittest.mock import MagicMock

import pytest

# Add parent to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Must set env vars before importing config
os.environ.setdefault("TRADING_ENV", "SIMULATE")
os.environ.setdefault("LEVELS_FILE", "test_levels.json")

# Mock the moomoo module before importing trade_moomoo
moomoo_mock = MagicMock()
moomoo_mock.TrdEnv.SIMULATE = "SIMULATE"
moomoo_mock.TrdEnv.REAL = "REAL"
moomoo_mock.RET_OK = 0
sys.modules["moomoo"] = moomoo_mock

import config
from trade_moomoo import is_filled, load_levels, round_price


class TestRoundPrice:
    def test_float(self):
        assert round_price(1.23456) == 1.235

    def test_string(self):
        assert round_price(".63") == 0.63

    def test_integer(self):
        assert round_price(10) == 10.0

    def test_three_decimals(self):
        assert round_price(1.9995) == 2.0


class TestIsFilled:
    def test_none_returns_false(self):
        assert is_filled(None) is False

    def test_filled_status(self):
        row = {"order_status": "FILLED_ALL", "dealt_qty": 0, "qty": 1}
        assert is_filled(row) is True

    def test_partial_fill_not_complete(self):
        row = {"order_status": "SUBMITTED", "dealt_qty": 1, "qty": 10}
        assert is_filled(row) is False

    def test_full_dealt_qty(self):
        row = {"order_status": "SUBMITTED", "dealt_qty": 10, "qty": 10}
        assert is_filled(row) is True

    def test_zero_qty(self):
        row = {"order_status": "SUBMITTED", "dealt_qty": 0, "qty": 0}
        assert is_filled(row) is False


class TestLoadLevels:
    def test_valid_levels(self, tmp_path):
        levels_file = tmp_path / "levels.json"
        levels_file.write_text(json.dumps([
            {"ticker": "AAPL", "holdPrice": "150.50"},
            {"ticker": "TSLA", "holdPrice": "200.00"},
        ]))
        original = config.LEVELS_FILE
        config.LEVELS_FILE = str(levels_file)
        try:
            result = load_levels()
            assert "AAPL" in result
            assert "TSLA" in result
            assert result["AAPL"]["hold_price"] == 150.50
            assert result["AAPL"]["code"] == "US.AAPL"
        finally:
            config.LEVELS_FILE = original

    def test_skips_empty_ticker(self, tmp_path):
        levels_file = tmp_path / "levels.json"
        levels_file.write_text(json.dumps([
            {"ticker": "", "holdPrice": "10"},
            {"ticker": "SPY", "holdPrice": ""},
        ]))
        original = config.LEVELS_FILE
        config.LEVELS_FILE = str(levels_file)
        try:
            result = load_levels()
            assert len(result) == 0
        finally:
            config.LEVELS_FILE = original

    def test_skips_out_of_range_price(self, tmp_path):
        levels_file = tmp_path / "levels.json"
        levels_file.write_text(json.dumps([
            {"ticker": "BAD", "holdPrice": "-5"},
            {"ticker": "GOOD", "holdPrice": "50"},
        ]))
        original = config.LEVELS_FILE
        config.LEVELS_FILE = str(levels_file)
        try:
            result = load_levels()
            assert "BAD" not in result
            assert "GOOD" in result
        finally:
            config.LEVELS_FILE = original
