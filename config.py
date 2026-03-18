"""
Centralized configuration loaded from environment variables / .env file.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root
load_dotenv(Path(__file__).resolve().parent / ".env")


def _env(key: str, default: str = "") -> str:
    return os.getenv(key, default)


def _env_int(key: str, default: int = 0) -> int:
    return int(os.getenv(key, str(default)))


def _env_float(key: str, default: float = 0.0) -> float:
    return float(os.getenv(key, str(default)))


def _env_bool(key: str, default: bool = False) -> bool:
    return os.getenv(key, str(default)).lower() in ("1", "true", "yes")


# ── Moomoo ──────────────────────────────────────────────────────────────
MOOMOO_HOST: str = _env("MOOMOO_HOST", "127.0.0.1")
MOOMOO_PORT: int = _env_int("MOOMOO_PORT", 11111)
TRADING_ENV: str = _env("TRADING_ENV", "SIMULATE")  # SIMULATE or REAL
ORDER_QTY: int = _env_int("ORDER_QTY", 1)

# ── Interactive Brokers ─────────────────────────────────────────────────
IB_HOST: str = _env("IB_HOST", "127.0.0.1")
IB_PORT: int = _env_int("IB_PORT", 7497)
IB_CLIENT_ID: int = _env_int("IB_CLIENT_ID", 123)

# ── Trading parameters ──────────────────────────────────────────────────
PROFIT_TARGET_PCT: float = _env_float("PROFIT_TARGET_PCT", 0.10)   # 10 %
STOP_LOSS_PCT: float = _env_float("STOP_LOSS_PCT", 0.07)           # 7 %
ENTRY_TIMEOUT_POLLS: int = _env_int("ENTRY_TIMEOUT_POLLS", 180)    # polls
POLL_SECONDS: int = _env_int("POLL_SECONDS", 2)

# ── File paths ──────────────────────────────────────────────────────────
LEVELS_FILE: str = _env("LEVELS_FILE", "levels.json")
IB_PRICES_FILE: str = _env("IB_PRICES_FILE", "ib_prices.json")
LOG_DIR: str = _env("LOG_DIR", "trade_outputs")

# ── Risk management ────────────────────────────────────────────────────
MAX_DAILY_LOSS: float = _env_float("MAX_DAILY_LOSS", 500.0)        # dollars
MAX_OPEN_POSITIONS: int = _env_int("MAX_OPEN_POSITIONS", 5)
MAX_DAILY_TRADES: int = _env_int("MAX_DAILY_TRADES", 20)
MAX_POSITION_SIZE: int = _env_int("MAX_POSITION_SIZE", 100)        # shares

# ── Discord scraper ────────────────────────────────────────────────────
DISCORD_CHANNEL_URL: str = _env("DISCORD_CHANNEL_URL", "")
DISCORD_CHECK_INTERVAL: int = _env_int("DISCORD_CHECK_INTERVAL", 15)

# ── IB bridge ──────────────────────────────────────────────────────────
IB_RECONNECT_DELAY: int = _env_int("IB_RECONNECT_DELAY", 5)       # seconds
IB_MAX_RECONNECTS: int = _env_int("IB_MAX_RECONNECTS", 10)

# ── Stale price threshold ──────────────────────────────────────────────
STALE_PRICE_SECONDS: int = _env_int("STALE_PRICE_SECONDS", 30)
