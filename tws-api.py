from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
import threading

class IBapi(EWrapper, EClient):

    def __init__(self):
        EClient.__init__(self, self)

    def nextValidId(self, orderId):
        print("Connected")

        contract = Contract()
        contract.symbol = "SPY"
        contract.secType = "STK"
        contract.exchange = "SMART"
        contract.currency = "USD"

        # delayed data if no live subscription
        self.reqMarketDataType(3)

        # reqId, contract, barSize(5 sec), whatToShow, useRTH, options
        self.reqRealTimeBars(1, contract, 5, "TRADES", False, [])

    def realtimeBar(self, reqId, time, open_, high, low, close, volume, wap, count):
        print(
            f"Bar | O:{open_} H:{high} L:{low} C:{close} "
            f"Vol:{volume}"
        )

    def error(self, reqId, code, msg, advancedOrderRejectJson=""):
        print(code, msg)

app = IBapi()
app.connect("127.0.0.1", 4001, 123)

threading.Thread(target=app.run, daemon=True).start()