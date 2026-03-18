"""Tests for scrape/parse_tickers.py."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scrape"))

from parse_tickers import extract_ticker, combine_content


class TestExtractTicker:
    def test_valid_3_letter(self):
        assert extract_ticker("SPY bullish setup") == "SPY"

    def test_valid_4_letter(self):
        assert extract_ticker("AAPL levels: 150 then 155") == "AAPL"

    def test_lowercase_ignored(self):
        assert extract_ticker("spy bullish") is None

    def test_mixed_case_ignored(self):
        assert extract_ticker("Spy levels") is None

    def test_too_short(self):
        assert extract_ticker("AB something") is None

    def test_too_long(self):
        assert extract_ticker("ABCDE something") is None

    def test_empty(self):
        assert extract_ticker("") is None

    def test_none(self):
        assert extract_ticker(None) is None

    def test_ticker_at_end(self):
        assert extract_ticker("SPY") == "SPY"

    def test_ticker_with_number_after(self):
        assert extract_ticker("TSLA100") is None

    def test_whitespace_prefix(self):
        assert extract_ticker("  AIRE levels") == "AIRE"


class TestCombineContent:
    def test_single(self):
        assert combine_content(["hello"]) == "hello"

    def test_multiple(self):
        assert combine_content(["a", "b", "c"]) == "a\n\nb\n\nc"

    def test_empty(self):
        assert combine_content([]) == ""
