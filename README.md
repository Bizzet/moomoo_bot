# moomoo_bot

Automated trading bot that scrapes Discord for trading signals, monitors real-time prices via Interactive Brokers, and executes trades on the moomoo platform with stop-loss / take-profit OCO (One-Cancels-Other) logic.

## Architecture

```
Discord Channel
       |
       | (discord_scraper.py — Playwright, continuous monitoring)
       v
discord_messages_*.json
       |
       | (parse_tickers.py — regex extraction)
       v
ticker_messages.json
       |
       | (filter_levels.py — price level & hold price parsing)
       v
ticker_levels.json  ──>  levels.json
       |
       |   ┌─────────────────────────────┐
       |   │ ib_bridge.py                │
       |   │ (IBKR 5-second real-time    │
       |   │  bars → ib_prices.json)     │
       |   └──────────┬──────────────────┘
       |              |
       v              v
┌──────────────────────────────────┐
│ trade_moomoo.py                  │
│ 1. Load levels from JSON         │
│ 2. Poll ib_prices.json           │
│ 3. When close <= hold price      │
│ 4. Risk check (daily loss, caps) │
│ 5. BUY limit order               │
│ 6. Wait for fill                 │
│ 7. Place TP (profit target %)    │
│ 8. Place SL (stop loss %)        │
│ 9. OCO: cancel loser on fill     │
└──────────────────────────────────┘
       |
       v
  moomoo (OpenD API)
```

## Prerequisites

You need the following installed and running **before** using this bot:

### 1. Python 3.10+

Check your version:
```bash
python3 --version
```

### 2. moomoo OpenD (local gateway)

OpenD is moomoo's local API gateway. The trading bot connects to it at `127.0.0.1:11111`.

1. Download OpenD from [moomoo's developer site](https://openapi.moomoo.com/moomoo-api-doc/en/intro/intro.html)
2. Install and launch it
3. Log in with your moomoo account
4. Verify it's running — you should see it listening on port `11111`

> **Note:** For paper trading, OpenD must be connected to a simulated account. Switch to a real account only when you are ready for live trading by setting `TRADING_ENV=REAL` in `.env`.

### 3. Interactive Brokers TWS or IB Gateway

The IB bridge (`ib_bridge.py`) connects to IBKR for real-time 5-second price bars.

1. Download [Trader Workstation (TWS)](https://www.interactivebrokers.com/en/trading/tws.php) or [IB Gateway](https://www.interactivebrokers.com/en/trading/ibgateway-stable.php)
2. In TWS/Gateway settings, enable the API:
   - **Edit → Global Configuration → API → Settings**
   - Check **"Enable ActiveX and Socket Clients"**
   - Set **Socket port** to `7497` (or change `IB_PORT` in `.env`)
   - Uncheck **"Read-Only API"** if you want order placement (not needed for price bridge)
3. Launch TWS/Gateway and log in

### 4. IBKR Python SDK (`ibapi`)

The `ibapi` package is **not on PyPI**. You must install it from IB's source distribution:

1. Download the API source from [IB's API page](https://interactivebrokers.github.io/)
   - Under "API Software", download the latest version
2. Extract the archive and install the Python package:
   ```bash
   cd ~/Downloads/twsapi_macunix.*/IBJts/source/pythonclient
   python3 setup.py install
   ```
   Or if using a virtual environment (recommended):
   ```bash
   source /path/to/moomoo_bot/.venv/bin/activate
   cd ~/Downloads/twsapi_macunix.*/IBJts/source/pythonclient
   pip install .
   ```

> **Alternative:** Some users have success with `pip install ibapi` from PyPI, but the official source is more reliable.

### 5. Playwright Chromium (for Discord scraper only)

Only needed if you're using the Discord scraper. Installed during the setup steps below.

---

## Installation

```bash
# 1. Clone the repo
git clone https://github.com/Bizzet/moomoo_bot.git
cd moomoo_bot

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate          # macOS / Linux
# .venv\Scripts\activate           # Windows (Command Prompt)
# .venv\Scripts\Activate.ps1      # Windows (PowerShell)

# 3. Install Python dependencies
pip install -r requirements.txt

# 4. Install Playwright browser (only needed for Discord scraper)
playwright install chromium

# 5. Create your .env configuration file
cp .env.example .env
```

### Configuring `.env`

Open `.env` in a text editor and update these values at minimum:

```bash
# REQUIRED: Set your Discord channel URL (for the scraper)
DISCORD_CHANNEL_URL=https://discord.com/channels/YOUR_SERVER_ID/YOUR_CHANNEL_ID

# RECOMMENDED: Review trading parameters
TRADING_ENV=SIMULATE              # Keep as SIMULATE until you're ready for live
ORDER_QTY=1                       # Shares per trade
PROFIT_TARGET_PCT=0.10            # 10% take-profit
STOP_LOSS_PCT=0.07                # 7% stop-loss

# RECOMMENDED: Review risk limits
MAX_DAILY_LOSS=500.0              # Stop trading after losing $500
MAX_OPEN_POSITIONS=5              # Max 5 positions at once
MAX_DAILY_TRADES=20               # Max 20 trades per day
```

All variables have sensible defaults — see the full [Configuration Reference](#configuration-reference) below.

> **Important:** The `.env` file contains your personal settings and is excluded from git via `.gitignore`. Never commit it.

### Creating `levels.json`

The trading bot reads entry signals from a `levels.json` file in the project root. You can generate it from Discord signals or create it manually.

**Option A: Generate from Discord (full pipeline)**
```bash
# Run from project root
cd scrape
python discord_scraper.py          # Scrape messages (Ctrl+C to stop)
python parse_tickers.py            # Extract tickers → ticker_messages.json
python filter_levels.py            # Extract levels → ticker_levels.json
cp ticker_levels.json ../levels.json
cd ..
```

**Option B: Create manually**

Create `levels.json` in the project root with this format:
```json
[
  {
    "ticker": "AAPL",
    "levels": "150 then 155 then 160",
    "holdPrice": "150"
  },
  {
    "ticker": "TSLA",
    "levels": "200 then 210 then 220",
    "holdPrice": "200"
  }
]
```

Each entry needs:
- `ticker` — the stock symbol (must match IB's symbol)
- `holdPrice` — the price at which to enter a buy limit order (required)
- `levels` — resistance levels separated by "then" (informational, not used by trading bot directly)

---

## Usage

### Full Pipeline (3 terminals)

Make sure your virtual environment is activated in each terminal (`source .venv/bin/activate`).

```bash
# Terminal 1: Start the IB price bridge
python ib_bridge.py
# Subscribes to real-time bars for all tickers in levels.json
# Writes latest prices to ib_prices.json continuously
# Auto-reconnects if IBKR disconnects

# Terminal 2: Run the trading bot
python trade_moomoo.py
# Monitors ib_prices.json for entry triggers
# Executes trades on moomoo via OpenD
# Press Ctrl+C for graceful shutdown (cancels all open orders)

# Terminal 3 (run periodically to refresh signals):
cd scrape
python discord_scraper.py          # Scrape new Discord messages
python parse_tickers.py            # Parse tickers
python filter_levels.py            # Extract levels
cp ticker_levels.json ../levels.json
cd ..
# The trading bot will pick up the new levels on its next loop iteration
```

### Individual Components

**Discord Scraper** — continuously monitors a Discord channel:
```bash
cd scrape
python discord_scraper.py
# First run: browser opens for Discord login, auth is saved for future runs
# Subsequent runs: uses saved auth automatically
# Output: discord_messages_YYYYMMDD_HHMMSS.json
# Press Ctrl+C to stop
```

**Ticker Parser** — extracts ticker symbols from scraped messages:
```bash
cd scrape
python parse_tickers.py                              # uses most recent discord_messages file
python parse_tickers.py discord_messages_20251224.json  # or specify a file
# Output: ticker_messages.json
```

**Level Filter** — extracts hold prices and resistance levels:
```bash
cd scrape
python filter_levels.py                    # uses ticker_messages.json
python filter_levels.py my_tickers.json    # or specify a file
# Output: ticker_levels.json
```

> **Important:** The scrape scripts (`parse_tickers.py`, `filter_levels.py`) must be run from the `scrape/` directory because they look for input files in the current working directory.

**IB Bridge** — streams real-time 5-second bars from IBKR:
```bash
python ib_bridge.py
# Output: ib_prices.json (updated every 5 seconds)
# Auto-reconnects on disconnect (configurable via IB_RECONNECT_DELAY and IB_MAX_RECONNECTS)
```

**Trading Bot** — the main engine:
```bash
python trade_moomoo.py
# Reads: levels.json (entry signals) + ib_prices.json (live prices)
# Connects to: moomoo OpenD
# Graceful shutdown: Ctrl+C cancels all open orders, logs session summary
```

---

## Configuration Reference

All settings are in `.env` (loaded by `config.py`). Every variable has a default so the bot works out of the box with a local setup.

### Trading

| Variable | Default | Description |
|---|---|---|
| `TRADING_ENV` | `SIMULATE` | `SIMULATE` for paper trading, `REAL` for live |
| `ORDER_QTY` | `1` | Number of shares per trade |
| `PROFIT_TARGET_PCT` | `0.10` | Take-profit percentage above fill price (0.10 = 10%) |
| `STOP_LOSS_PCT` | `0.07` | Stop-loss percentage below fill price (0.07 = 7%) |
| `ENTRY_TIMEOUT_POLLS` | `180` | Max polling iterations before abandoning entry (~6 min at 2s polls) |
| `POLL_SECONDS` | `2` | Seconds between API polls |

### Risk Management

| Variable | Default | Description |
|---|---|---|
| `MAX_DAILY_LOSS` | `500.0` | Halt all trading when cumulative daily loss exceeds this (dollars) |
| `MAX_OPEN_POSITIONS` | `5` | Max simultaneous open positions |
| `MAX_DAILY_TRADES` | `20` | Max number of entries per session |
| `MAX_POSITION_SIZE` | `100` | Max shares per individual position |

### Connections

| Variable | Default | Description |
|---|---|---|
| `MOOMOO_HOST` | `127.0.0.1` | moomoo OpenD host |
| `MOOMOO_PORT` | `11111` | moomoo OpenD port |
| `IB_HOST` | `127.0.0.1` | IBKR TWS/Gateway host |
| `IB_PORT` | `7497` | IBKR TWS/Gateway API port |
| `IB_CLIENT_ID` | `123` | IBKR client ID (must be unique per connection) |
| `DISCORD_CHANNEL_URL` | *(empty)* | Full Discord channel URL to scrape |
| `DISCORD_CHECK_INTERVAL` | `15` | Seconds between Discord message checks |

### Reliability

| Variable | Default | Description |
|---|---|---|
| `IB_RECONNECT_DELAY` | `5` | Base seconds between IB reconnect attempts (increases with retries) |
| `IB_MAX_RECONNECTS` | `10` | Max reconnect attempts before the bridge exits |
| `STALE_PRICE_SECONDS` | `30` | Log a warning if `ib_prices.json` is older than this |

### File Paths

| Variable | Default | Description |
|---|---|---|
| `LEVELS_FILE` | `levels.json` | Path to the entry signals file |
| `IB_PRICES_FILE` | `ib_prices.json` | Path where the IB bridge writes prices |
| `LOG_DIR` | `trade_outputs` | Directory for log files |

---

## Risk Management

The bot enforces several safety limits (all configurable in `.env`):

- **Daily loss cap**: Trading halts when cumulative realized loss exceeds `MAX_DAILY_LOSS`
- **Position limit**: No new entries when `MAX_OPEN_POSITIONS` are already open
- **Trade count cap**: No new entries after `MAX_DAILY_TRADES` in a session
- **Position size limit**: Rejects orders exceeding `MAX_POSITION_SIZE` shares
- **Stale price detection**: Warns if `ib_prices.json` hasn't been updated in `STALE_PRICE_SECONDS`
- **Graceful shutdown**: Ctrl+C cancels all open orders before exiting

A session summary with P&L, trade count, and open positions is logged on shutdown.

---

## Project Structure

```
moomoo_bot/
├── config.py               # Centralized config from .env
├── logger.py               # Structured logging (console + rotating file)
├── risk_manager.py          # Risk limits enforcement
├── trade_moomoo.py          # Main trading bot
├── ib_bridge.py             # IBKR real-time price bridge
├── requirements.txt         # Python dependencies
├── .env.example             # Configuration template (copy to .env)
├── .env                     # Your local config (not committed to git)
├── levels.json              # Entry signals (generated or manual)
├── .gitignore
├── scrape/
│   ├── discord_scraper.py   # Playwright Discord scraper
│   ├── parse_tickers.py     # Ticker extraction from messages
│   └── filter_levels.py     # Price level / hold price parsing
├── tests/
│   ├── test_config.py       # Config loading tests
│   ├── test_trade_logic.py  # round_price, is_filled, load_levels
│   ├── test_risk_manager.py # Risk limit enforcement tests
│   ├── test_parse_tickers.py# Ticker regex tests
│   └── test_filter_levels.py# Level extraction tests
├── examples/
│   ├── trade_example.py     # Simple moomoo trade demo
│   ├── tws_api_example.py   # Basic IBKR connection demo
│   └── get_funds_example.py # moomoo subscription demo
└── trade_outputs/           # Logs (created automatically at runtime)
```

---

## Testing

```bash
source .venv/bin/activate
python -m pytest tests/ -v
```

Tests mock the moomoo SDK so they run without OpenD or any live connections. 52 tests covering:
- Config defaults and validation
- `round_price`, `is_filled`, `load_levels` logic
- Risk manager (all limit types, P&L accumulation)
- Ticker extraction regex edge cases
- Level/hold-price parsing and consolidation

---

## Logging

All components use structured logging via `logger.py`:
- **Console:** timestamped, leveled output
- **File:** rotating log files in `trade_outputs/` (5 MB max, 5 backups)
- **Format:** `[2026-03-18 14:30:00] INFO trade: AAPL: entry filled at 150.50`

---

## Migrating from the Old Version

If you previously ran this bot before the config/logging overhaul, here's what changed:

1. **`.env` file is now required** — Previously all settings were hardcoded. Now run `cp .env.example .env` and edit as needed. The defaults match the old hardcoded values, so the bot behaves the same out of the box.

2. **New dependency: `python-dotenv`** — Run `pip install -r requirements.txt` to install it.

3. **`trade.py`, `tws-api.py`, `get_funds.py` moved** — These example files are now in `examples/`. They were not part of the main bot pipeline and are unchanged.

4. **Logging changed** — Output now goes to both console and rotating log files in `trade_outputs/`. The old `trade_log_YYYYMMDD.txt` per-run files are replaced by a single daily log file `bot_YYYYMMDD.log`.

5. **Risk management is active by default** — The bot now enforces daily loss limits, position caps, and trade count limits. Review the defaults in `.env` and adjust if they're too restrictive for your setup.

6. **Discord channel URL moved to `.env`** — Previously hardcoded in `discord_scraper.py`. Set `DISCORD_CHANNEL_URL` in your `.env` file.

7. **Scraper scripts must run from `scrape/` directory** — This was always the case, but is now documented explicitly.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: No module named 'dotenv'` | Run `pip install python-dotenv` (make sure your venv is activated) |
| `ModuleNotFoundError: No module named 'moomoo'` | Run `pip install moomoo-api` and ensure moomoo OpenD is running |
| `ModuleNotFoundError: No module named 'ibapi'` | Install from IB source — see [Prerequisites](#3-interactive-brokers-tws-or-ib-gateway) above |
| `FileNotFoundError: levels.json` | Create `levels.json` — see [Creating levels.json](#creating-levelsjson) above |
| IB bridge keeps disconnecting | Check TWS is running and API is enabled; increase `IB_MAX_RECONNECTS` in `.env` |
| `ib_prices.json is stale` warning | Ensure `ib_bridge.py` is running in another terminal |
| Discord scraper can't log in | Delete `scrape/discord_context/` directory and re-authenticate |
| `Risk limit reached` — skipping entries | Adjust `MAX_DAILY_LOSS`, `MAX_OPEN_POSITIONS`, `MAX_DAILY_TRADES` in `.env` |
| Orders not filling | Check `TRADING_ENV=SIMULATE`, verify market hours are active, check OpenD connection |
| `DISCORD_CHANNEL_URL not set` | Add your Discord channel URL to `.env` |
| Tests fail with `ModuleNotFoundError` | Run tests from the project root with the venv activated: `python -m pytest tests/ -v` |
