
import json
import math
import os
import time
from datetime import datetime
from moomoo import (
    OpenSecTradeContext,
    TrdSide,
    TrdEnv,
    OrderType,
    ModifyOrderOp,
    TrdMarket,
    SecurityFirm,
    RET_OK,
)

LEVELS_FILE = "levels.json"
IB_PRICES_FILE = "ib_prices.json"

HOST = "127.0.0.1"
PORT = 11111

TRD_ENV = TrdEnv.SIMULATE   # change to TrdEnv.REAL only when ready
QTY = 1

POLL_SECONDS = 2
LOG_DIR = "trade_outputs"

os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, f"trade_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")

def log(msg):
    print(msg)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(msg + "\n")

def round_price(p):
    # moomoo docs show prices rounded to 3 decimals in order data
    return round(float(p), 3)

def load_levels():
    with open(LEVELS_FILE, "r", encoding="utf-8") as f:
        rows = json.load(f)

    out = {}
    for row in rows:
        ticker = (row.get("ticker") or "").strip().upper()
        hp = (row.get("holdPrice") or "").strip()
        if not ticker or not hp:
            continue
        out[ticker] = {
            "ticker": ticker,
            "hold_price": float(hp),
            "code": f"US.{ticker}",
        }
    return out

def load_ib_prices():
    if not os.path.exists(IB_PRICES_FILE):
        return {}
    with open(IB_PRICES_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def place_buy_limit(trd_ctx, code, qty, price, remark):
    ret, data = trd_ctx.place_order(
        price=round_price(price),
        qty=qty,
        code=code,
        trd_side=TrdSide.BUY,
        order_type=OrderType.NORMAL,   # limit order
        trd_env=TRD_ENV,
        remark=remark,
    )
    return ret, data

def place_take_profit(trd_ctx, code, qty, price, remark):
    ret, data = trd_ctx.place_order(
        price=round_price(price),
        qty=qty,
        code=code,
        trd_side=TrdSide.SELL,
        order_type=OrderType.NORMAL,   # sell limit
        trd_env=TRD_ENV,
        remark=remark,
    )
    return ret, data

def place_stop_loss(trd_ctx, code, qty, stop_price, remark):
    # For stop-style orders moomoo requires aux_price
    # Some SDK builds use OrderType.STOP. If your installed enum name differs,
    # inspect OrderType in Python and substitute the correct stop-order enum.
    ret, data = trd_ctx.place_order(
        price=round_price(stop_price),      # placeholder / order price
        qty=qty,
        code=code,
        trd_side=TrdSide.SELL,
        order_type=OrderType.STOP,
        aux_price=round_price(stop_price),  # trigger price
        trd_env=TRD_ENV,
        remark=remark,
    )
    return ret, data

def get_order_row(trd_ctx, order_id):
    ret, data = trd_ctx.order_list_query(order_id=order_id, trd_env=TRD_ENV, refresh_cache=True)
    if ret != RET_OK or data is None or data.shape[0] == 0:
        return None
    return data.iloc[0]

def cancel_order(trd_ctx, order_id):
    ret, data = trd_ctx.modify_order(
        ModifyOrderOp.CANCEL,
        order_id,
        0,
        0,
        trd_env=TRD_ENV,
    )
    return ret, data

def is_filled(order_row):
    if order_row is None:
        return False
    status = str(order_row["order_status"]).upper()
    dealt_qty = float(order_row.get("dealt_qty", 0) or 0)
    qty = float(order_row.get("qty", 0) or 0)
    return dealt_qty > 0 and dealt_qty >= qty or "FILLED" in status

def main():
    levels = load_levels()
    log(f"Loaded {len(levels)} symbols")
    seen_entries = set()

    trd_ctx = OpenSecTradeContext(
        filter_trdmarket=TrdMarket.US,
        host=HOST,
        port=PORT,
        security_firm=SecurityFirm.FUTUINC,
    )

    try:
        while True:
            ib_prices = load_ib_prices()

            for ticker, info in levels.items():
                if ticker in seen_entries:
                    continue

                ib_bar = ib_prices.get(ticker)
                if not ib_bar:
                    continue

                current_close = float(ib_bar["close"])
                hold_price = float(info["hold_price"])
                code = info["code"]

                # Trigger condition:
                # when IB 5-second close is at or below your hold price,
                # submit a buy limit at the hold price.
                if current_close <= hold_price:
                    log(f"{ticker}: IB close {current_close} <= hold {hold_price}. Sending buy limit.")

                    ret, data = place_buy_limit(
                        trd_ctx,
                        code=code,
                        qty=QTY,
                        price=hold_price,
                        remark=f"entry_{ticker}_{hold_price}",
                    )

                    if ret != RET_OK:
                        log(f"{ticker}: entry order failed: {data}")
                        continue

                    entry_order_id = data["order_id"][0]
                    log(f"{ticker}: entry order submitted: {entry_order_id}")

                    # Wait for fill
                    filled = False
                    fill_price = hold_price

                    for _ in range(180):  # up to ~6 minutes at 2-second polls
                        row = get_order_row(trd_ctx, entry_order_id)
                        if row is None:
                            time.sleep(POLL_SECONDS)
                            continue

                        if is_filled(row):
                            dealt_avg = float(row.get("dealt_avg_price", 0) or 0)
                            fill_price = dealt_avg if dealt_avg > 0 else hold_price
                            filled = True
                            log(f"{ticker}: entry filled at {fill_price}")
                            break

                        time.sleep(POLL_SECONDS)

                    if not filled:
                        log(f"{ticker}: entry did not fill in time")
                        seen_entries.add(ticker)
                        continue

                    stop_price = round_price(fill_price * 0.93)
                    target_price = round_price(fill_price * 1.10)

                    log(f"{ticker}: stop={stop_price} target={target_price}")

                    # Place exits
                    ret_tp, data_tp = place_take_profit(
                        trd_ctx,
                        code=code,
                        qty=QTY,
                        price=target_price,
                        remark=f"tp_{ticker}_{target_price}",
                    )
                    if ret_tp != RET_OK:
                        log(f"{ticker}: take-profit failed: {data_tp}")
                        seen_entries.add(ticker)
                        continue

                    tp_order_id = data_tp["order_id"][0]
                    log(f"{ticker}: take-profit submitted: {tp_order_id}")

                    ret_sl, data_sl = place_stop_loss(
                        trd_ctx,
                        code=code,
                        qty=QTY,
                        stop_price=stop_price,
                        remark=f"sl_{ticker}_{stop_price}",
                    )
                    if ret_sl != RET_OK:
                        log(f"{ticker}: stop-loss failed: {data_sl}")
                        seen_entries.add(ticker)
                        continue

                    sl_order_id = data_sl["order_id"][0]
                    log(f"{ticker}: stop-loss submitted: {sl_order_id}")

                    # Emulate OCO:
                    # whichever exit fills first cancels the other
                    while True:
                        tp_row = get_order_row(trd_ctx, tp_order_id)
                        sl_row = get_order_row(trd_ctx, sl_order_id)

                        tp_filled = is_filled(tp_row)
                        sl_filled = is_filled(sl_row)

                        if tp_filled:
                            log(f"{ticker}: take-profit filled, canceling stop-loss")
                            cancel_order(trd_ctx, sl_order_id)
                            break

                        if sl_filled:
                            log(f"{ticker}: stop-loss filled, canceling take-profit")
                            cancel_order(trd_ctx, tp_order_id)
                            break

                        time.sleep(POLL_SECONDS)

                    seen_entries.add(ticker)

            time.sleep(POLL_SECONDS)

    finally:
        trd_ctx.close()

if __name__ == "__main__":
    main()