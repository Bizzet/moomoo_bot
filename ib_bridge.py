import json
import os
import threading
import time
from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract

LEVELS_FILE = "levels.json"
OUT_FILE = "ib_prices.json"
IB_HOST = "127.0.0.1"
IB_PORT = 7497
CLIENT_ID = 123

class IBBridge(EWrapper, EClient):
    def __init__(self, tickers):
        EClient.__init__(self, self)
        self.tickers = tickers
        self.reqid_to_symbol = {}
        self.latest = {}
        self.next_req_id = 1

    def nextValidId(self, orderId):
        print("Connected to IBKR")
        for symbol in self.tickers:
            contract = Contract()
            contract.symbol = symbol
            contract.secType = "STK"
            contract.exchange = "SMART"
            contract.currency = "USD"

            req_id = self.next_req_id
            self.next_req_id += 1
            self.reqid_to_symbol[req_id] = symbol

            # 5-second bars only
            self.reqRealTimeBars(req_id, contract, 5, "TRADES", False, [])

    def realtimeBar(self, reqId, bar_time, open_, high, low, close, volume, wap, count):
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

        with open(OUT_FILE, "w", encoding="utf-8") as f:
            json.dump(self.latest, f, indent=2)

        print(f"{symbol} | close={close} high={high} low={low} vol={volume}")

    def error(self, reqId, errorCode, errorString, advancedOrderRejectJson=""):
        print(f"IB {errorCode}: {errorString}")

def load_tickers():
    with open(LEVELS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    tickers = []
    for row in data:
        t = (row.get("ticker") or "").strip().upper()
        hp = (row.get("holdPrice") or "").strip()
        if t and hp:
            tickers.append(t)
    return tickers

if __name__ == "__main__":
    tickers = load_tickers()
    app = IBBridge(tickers)
    app.connect(IB_HOST, IB_PORT, CLIENT_ID)

    t = threading.Thread(target=app.run, daemon=True)
    t.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Stopping IB bridge...")
        for req_id in list(app.reqid_to_symbol.keys()):
            app.cancelRealTimeBars(req_id)
        app.disconnect()