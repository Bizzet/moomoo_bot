"""Tests for scrape/filter_levels.py."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scrape"))

from filter_levels import extract_levels_from_text, extract_hold_price, consolidate_levels


class TestExtractLevels:
    def test_basic_levels(self):
        text = "AIRE levels: .63 then .65 then .6740"
        levels = extract_levels_from_text(text, "AIRE")
        assert ".63" in levels or "63" in levels
        assert len(levels) >= 2

    def test_no_levels(self):
        text = "AAPL bullish setup"
        levels = extract_levels_from_text(text, "AAPL")
        assert levels == []

    def test_wrong_ticker(self):
        text = "TSLA levels: 200 then 210"
        levels = extract_levels_from_text(text, "AAPL")
        assert levels == []


class TestExtractHoldPrice:
    def test_to_hold_pattern(self):
        text = "AIRE to hold .63"
        assert extract_hold_price(text, "AIRE") == ".63"

    def test_no_hold_price(self):
        text = "AAPL bullish"
        assert extract_hold_price(text, "AAPL") == ""

    def test_hold_in_context(self):
        text = "TSLA to hold 200.50 for big R"
        price = extract_hold_price(text, "TSLA")
        assert price in ("200.50", "200")


class TestConsolidateLevels:
    def test_dedup_and_sort(self):
        levels = [".65", ".63", ".65", ".70"]
        result = consolidate_levels(levels)
        assert result == ".63 then .65 then .70"

    def test_empty(self):
        assert consolidate_levels([]) == ""

    def test_single(self):
        assert consolidate_levels(["1.50"]) == "1.50"

    def test_numeric_sort(self):
        levels = ["10", "2", "5"]
        result = consolidate_levels(levels)
        assert result == "2 then 5 then 10"
