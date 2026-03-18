"""
Interactive Brokers bridge: subscribes to real-time 5-second bars
and writes latest prices to ib_prices.json for the trading bot.
"""

import json
import signal
import threading
import time
from typing import Any

from ibapi.client import EClient
from ibapi.contract import Contract
from ibapi.wrapper import EWrapper

import config
from logger import get_logger

log = get_logger("ib_bridge")

_shutdown_requested = False


def _signal_handler(signum: int, frame: Any) -> None:
    global _shutdown_requested
    _shutdown_requested = True
    log.warning("Shutdown signal received")


signal.signal(signal.SIGINT, _signal_handler)
signal.signal(signal.SIGTERM, _signal_handler)


class IBBridge(EWrapper, EClient):
    def __init__(self, tickers: list[str]) -> None:
        EClient.__init__(self, self)
        self.tickers = tickers
        self.reqid_to_symbol: dict[int, str] = {}
        self.latest: dict[str, dict[str, Any]] = {}
        self.next_req_id: int = 1

    def nextValidId(self, orderId: int) -> None:
        log.info("Connected to IBKR")
        for symbol in self.tickers:
            contract = Contract()
            contract.symbol = symbol
            contract.secType = "STK"
            contract.exchange = "SMART"
            contract.currency = "USD"

            req_id = self.next_req_id
            self.next_req_id += 1
            self.reqid_to_symbol[req_id] = symbol

            self.reqRealTimeBars(req_id, contract, 5, "TRADES", False, [])
            log.info(f"Subscribed to {symbol} (reqId={req_id})")

    def realtimeBar(
        self,
        reqId: int,
        bar_time: int,
        open_: float,
        high: float,
        low: float,
        close: float,
        volume: int,
        wap: float,
        count: int,
    ) -> None:
        symbol = self.reqid_to_symbol.get(reqId)
        if not symbol:
            return

        self.latest[symbol] = {
            "time": bar_time,
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
        }

        try:
            with open(config.IB_PRICES_FILE, "w", encoding="utf-8") as f:
                json.dump(self.latest, f, indent=2)
        except OSError as e:
            log.error(f"Failed to write {config.IB_PRICES_FILE}: {e}")

        log.debug(f"{symbol} | close={close} high={high} low={low} vol={volume}")

    def error(self, reqId: int, errorCode: int, errorString: str, advancedOrderRejectJson: str = "") -> None:
        log.error(f"IB error {errorCode}: {errorString}")

    def connectionClosed(self) -> None:
        log.warning("IBKR connection closed")

    def cancel_all_subscriptions(self) -> None:
        for req_id in list(self.reqid_to_symbol.keys()):
            try:
                self.cancelRealTimeBars(req_id)
            except Exception as e:
                log.error(f"Failed to cancel reqId {req_id}: {e}")
        log.info("All subscriptions cancelled")


def load_tickers() -> list[str]:
    """Load tickers from levels.json."""
    with open(config.LEVELS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    tickers: list[str] = []
    for row in data:
        t = (row.get("ticker") or "").strip().upper()
        hp = (row.get("holdPrice") or "").strip()
        if t and hp:
            tickers.append(t)
    return tickers


def run_with_reconnect() -> None:
    """Run the IB bridge with automatic reconnection."""
    reconnect_count = 0

    while not _shutdown_requested and reconnect_count < config.IB_MAX_RECONNECTS:
        try:
            tickers = load_tickers()
            log.info(f"Loaded {len(tickers)} tickers")

            app = IBBridge(tickers)
            app.connect(config.IB_HOST, config.IB_PORT, config.IB_CLIENT_ID)

            t = threading.Thread(target=app.run, daemon=True)
            t.start()

            while not _shutdown_requested and t.is_alive():
                time.sleep(1)

            if _shutdown_requested:
                log.info("Shutting down IB bridge...")
                app.cancel_all_subscriptions()
                app.disconnect()
                break

            # Thread died — try reconnecting
            reconnect_count += 1
            delay = min(config.IB_RECONNECT_DELAY * reconnect_count, 60)
            log.warning(f"Connection lost — reconnecting in {delay}s (attempt {reconnect_count}/{config.IB_MAX_RECONNECTS})")
            time.sleep(delay)

        except Exception as e:
            reconnect_count += 1
            delay = min(config.IB_RECONNECT_DELAY * reconnect_count, 60)
            log.error(f"IB bridge error: {e} — reconnecting in {delay}s")
            time.sleep(delay)

    if reconnect_count >= config.IB_MAX_RECONNECTS:
        log.error(f"Max reconnect attempts ({config.IB_MAX_RECONNECTS}) reached — exiting")


if __name__ == "__main__":
    run_with_reconnect()
