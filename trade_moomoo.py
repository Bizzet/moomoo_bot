"""
Automated trading bot: monitors IB prices, executes trades on moomoo with OCO exits.
"""

import json
import os
import signal
import sys
import time
from datetime import datetime
from typing import Any

from moomoo import (
    ModifyOrderOp,
    OpenSecTradeContext,
    OrderType,
    RET_OK,
    SecurityFirm,
    TrdEnv,
    TrdMarket,
    TrdSide,
)

import config
from logger import get_logger
from risk_manager import RiskManager

log = get_logger("trade")

# ── Resolve trading environment enum ────────────────────────────────────
TRD_ENV = TrdEnv.REAL if config.TRADING_ENV.upper() == "REAL" else TrdEnv.SIMULATE

# ── Graceful shutdown state ─────────────────────────────────────────────
_shutdown_requested = False
_open_order_ids: list[str] = []
_trd_ctx: OpenSecTradeContext | None = None


def _signal_handler(signum: int, frame: Any) -> None:
    global _shutdown_requested
    _shutdown_requested = True
    log.warning("Shutdown signal received — cleaning up open orders...")


signal.signal(signal.SIGINT, _signal_handler)
signal.signal(signal.SIGTERM, _signal_handler)


# ── Helpers ─────────────────────────────────────────────────────────────

def round_price(p: float | str) -> float:
    """Round to 3 decimal places (moomoo requirement)."""
    return round(float(p), 3)


def load_levels() -> dict[str, dict[str, Any]]:
    """Load ticker levels from JSON, validating each entry."""
    with open(config.LEVELS_FILE, "r", encoding="utf-8") as f:
        rows = json.load(f)

    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        ticker = (row.get("ticker") or "").strip().upper()
        hp = (row.get("holdPrice") or "").strip()
        if not ticker or not hp:
            continue
        price = float(hp)
        if price <= 0 or price > 100_000:
            log.warning(f"Skipping {ticker}: hold price {price} out of range")
            continue
        out[ticker] = {
            "ticker": ticker,
            "hold_price": price,
            "code": f"US.{ticker}",
        }
    return out


def load_ib_prices() -> dict[str, Any]:
    """Load latest IB prices, warning if the file is stale."""
    if not os.path.exists(config.IB_PRICES_FILE):
        return {}

    mtime = os.path.getmtime(config.IB_PRICES_FILE)
    age = time.time() - mtime
    if age > config.STALE_PRICE_SECONDS:
        log.warning(
            f"ib_prices.json is {age:.0f}s old (threshold {config.STALE_PRICE_SECONDS}s) — data may be stale"
        )

    with open(config.IB_PRICES_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Basic validation
    if not isinstance(data, dict):
        log.error("ib_prices.json is not a dict — returning empty")
        return {}
    return data


def _retry_api_call(func: Any, *args: Any, retries: int = 3, **kwargs: Any) -> tuple:
    """Retry a moomoo API call with exponential backoff."""
    last_err = None
    for attempt in range(retries):
        try:
            ret, data = func(*args, **kwargs)
            return ret, data
        except Exception as e:
            last_err = e
            wait = 2 ** attempt
            log.warning(f"API call failed (attempt {attempt + 1}/{retries}): {e} — retrying in {wait}s")
            time.sleep(wait)
    log.error(f"API call failed after {retries} retries: {last_err}")
    return -1, str(last_err)


# ── Order functions ─────────────────────────────────────────────────────

def place_buy_limit(trd_ctx: OpenSecTradeContext, code: str, qty: int, price: float, remark: str) -> tuple:
    return _retry_api_call(
        trd_ctx.place_order,
        price=round_price(price),
        qty=qty,
        code=code,
        trd_side=TrdSide.BUY,
        order_type=OrderType.NORMAL,
        trd_env=TRD_ENV,
        remark=remark,
    )


def place_take_profit(trd_ctx: OpenSecTradeContext, code: str, qty: int, price: float, remark: str) -> tuple:
    return _retry_api_call(
        trd_ctx.place_order,
        price=round_price(price),
        qty=qty,
        code=code,
        trd_side=TrdSide.SELL,
        order_type=OrderType.NORMAL,
        trd_env=TRD_ENV,
        remark=remark,
    )


def place_stop_loss(trd_ctx: OpenSecTradeContext, code: str, qty: int, stop_price: float, remark: str) -> tuple:
    return _retry_api_call(
        trd_ctx.place_order,
        price=round_price(stop_price),
        qty=qty,
        code=code,
        trd_side=TrdSide.SELL,
        order_type=OrderType.STOP,
        aux_price=round_price(stop_price),
        trd_env=TRD_ENV,
        remark=remark,
    )


def get_order_row(trd_ctx: OpenSecTradeContext, order_id: str) -> Any | None:
    ret, data = _retry_api_call(
        trd_ctx.order_list_query, order_id=order_id, trd_env=TRD_ENV, refresh_cache=True
    )
    if ret != RET_OK or data is None or data.shape[0] == 0:
        return None
    return data.iloc[0]


def cancel_order(trd_ctx: OpenSecTradeContext, order_id: str) -> tuple:
    return _retry_api_call(
        trd_ctx.modify_order, ModifyOrderOp.CANCEL, order_id, 0, 0, trd_env=TRD_ENV
    )


def is_filled(order_row: Any) -> bool:
    if order_row is None:
        return False
    status = str(order_row["order_status"]).upper()
    dealt_qty = float(order_row.get("dealt_qty", 0) or 0)
    qty = float(order_row.get("qty", 0) or 0)
    return (dealt_qty > 0 and dealt_qty >= qty) or ("FILLED" in status)


# ── Graceful shutdown ───────────────────────────────────────────────────

def _cancel_all_open_orders(trd_ctx: OpenSecTradeContext) -> None:
    """Cancel every tracked open order on shutdown."""
    for oid in _open_order_ids:
        try:
            log.info(f"Cancelling open order {oid}")
            cancel_order(trd_ctx, oid)
        except Exception as e:
            log.error(f"Failed to cancel order {oid}: {e}")
    _open_order_ids.clear()


# ── Main loop ───────────────────────────────────────────────────────────

def main() -> None:
    global _trd_ctx

    levels = load_levels()
    log.info(f"Loaded {len(levels)} symbols from {config.LEVELS_FILE}")
    seen_entries: set[str] = set()

    risk = RiskManager()
    log.info(
        f"Risk limits: max_loss=${config.MAX_DAILY_LOSS}, "
        f"max_positions={config.MAX_OPEN_POSITIONS}, "
        f"max_trades={config.MAX_DAILY_TRADES}"
    )

    _trd_ctx = OpenSecTradeContext(
        filter_trdmarket=TrdMarket.US,
        host=config.MOOMOO_HOST,
        port=config.MOOMOO_PORT,
        security_firm=SecurityFirm.FUTUINC,
    )

    try:
        while not _shutdown_requested:
            ib_prices = load_ib_prices()

            for ticker, info in levels.items():
                if _shutdown_requested:
                    break
                if ticker in seen_entries:
                    continue

                ib_bar = ib_prices.get(ticker)
                if not ib_bar:
                    continue

                current_close = float(ib_bar["close"])
                hold_price = float(info["hold_price"])
                code = info["code"]

                if current_close > hold_price:
                    continue

                # ── Risk checks ─────────────────────────────────────
                if not risk.can_trade():
                    log.warning(f"Risk limit reached — skipping {ticker}")
                    continue

                log.info(f"{ticker}: IB close {current_close} <= hold {hold_price}. Sending buy limit.")

                ret, data = place_buy_limit(
                    _trd_ctx, code=code, qty=config.ORDER_QTY,
                    price=hold_price, remark=f"entry_{ticker}_{hold_price}",
                )

                if ret != RET_OK:
                    log.error(f"{ticker}: entry order failed: {data}")
                    continue

                entry_order_id = data["order_id"][0]
                _open_order_ids.append(entry_order_id)
                risk.record_trade()
                log.info(f"{ticker}: entry order submitted: {entry_order_id}")

                # ── Wait for fill ───────────────────────────────────
                filled = False
                fill_price = hold_price

                for _ in range(config.ENTRY_TIMEOUT_POLLS):
                    if _shutdown_requested:
                        break
                    row = get_order_row(_trd_ctx, entry_order_id)
                    if row is None:
                        time.sleep(config.POLL_SECONDS)
                        continue

                    if is_filled(row):
                        dealt_avg = float(row.get("dealt_avg_price", 0) or 0)
                        fill_price = dealt_avg if dealt_avg > 0 else hold_price
                        filled = True
                        log.info(f"{ticker}: entry filled at {fill_price}")
                        break

                    time.sleep(config.POLL_SECONDS)

                if _shutdown_requested:
                    break

                if not filled:
                    log.warning(f"{ticker}: entry did not fill in time — cancelling")
                    cancel_order(_trd_ctx, entry_order_id)
                    _open_order_ids.remove(entry_order_id)
                    seen_entries.add(ticker)
                    continue

                _open_order_ids.remove(entry_order_id)

                # ── Place exits ─────────────────────────────────────
                stop_price = round_price(fill_price * (1 - config.STOP_LOSS_PCT))
                target_price = round_price(fill_price * (1 + config.PROFIT_TARGET_PCT))
                log.info(f"{ticker}: stop={stop_price} target={target_price}")

                ret_tp, data_tp = place_take_profit(
                    _trd_ctx, code=code, qty=config.ORDER_QTY,
                    price=target_price, remark=f"tp_{ticker}_{target_price}",
                )
                if ret_tp != RET_OK:
                    log.error(f"{ticker}: take-profit failed: {data_tp}")
                    seen_entries.add(ticker)
                    continue

                tp_order_id = data_tp["order_id"][0]
                _open_order_ids.append(tp_order_id)
                log.info(f"{ticker}: take-profit submitted: {tp_order_id}")

                ret_sl, data_sl = place_stop_loss(
                    _trd_ctx, code=code, qty=config.ORDER_QTY,
                    stop_price=stop_price, remark=f"sl_{ticker}_{stop_price}",
                )
                if ret_sl != RET_OK:
                    log.error(f"{ticker}: stop-loss failed: {data_sl}")
                    seen_entries.add(ticker)
                    continue

                sl_order_id = data_sl["order_id"][0]
                _open_order_ids.append(sl_order_id)
                log.info(f"{ticker}: stop-loss submitted: {sl_order_id}")

                risk.add_position(ticker)

                # ── OCO loop ────────────────────────────────────────
                while not _shutdown_requested:
                    tp_row = get_order_row(_trd_ctx, tp_order_id)
                    sl_row = get_order_row(_trd_ctx, sl_order_id)

                    if is_filled(tp_row):
                        pnl = (target_price - fill_price) * config.ORDER_QTY
                        risk.record_pnl(pnl)
                        log.info(f"{ticker}: take-profit filled (+${pnl:.2f}), canceling stop-loss")
                        cancel_order(_trd_ctx, sl_order_id)
                        break

                    if is_filled(sl_row):
                        pnl = (stop_price - fill_price) * config.ORDER_QTY
                        risk.record_pnl(pnl)
                        log.info(f"{ticker}: stop-loss filled (${pnl:.2f}), canceling take-profit")
                        cancel_order(_trd_ctx, tp_order_id)
                        break

                    time.sleep(config.POLL_SECONDS)

                # Clean up tracked orders
                for oid in (tp_order_id, sl_order_id):
                    if oid in _open_order_ids:
                        _open_order_ids.remove(oid)
                risk.remove_position(ticker)
                seen_entries.add(ticker)

            time.sleep(config.POLL_SECONDS)

    finally:
        if _open_order_ids:
            log.warning(f"Shutdown: cancelling {len(_open_order_ids)} open order(s)")
            _cancel_all_open_orders(_trd_ctx)
        risk.summary()
        _trd_ctx.close()
        log.info("Trading bot stopped.")


if __name__ == "__main__":
    main()
