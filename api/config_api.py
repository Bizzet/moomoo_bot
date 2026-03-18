"""
.env file parser/writer with comment preservation and atomic writes.
"""

import os
import re
import shutil

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_FILE = os.path.join(PROJECT_ROOT, ".env")
ENV_EXAMPLE = os.path.join(PROJECT_ROOT, ".env.example")

# Type map for validation — mirrors config.py helpers
_TYPE_MAP: dict[str, str] = {
    "MOOMOO_HOST": "str",
    "MOOMOO_PORT": "int",
    "TRADING_ENV": "str",
    "ORDER_QTY": "int",
    "IB_HOST": "str",
    "IB_PORT": "int",
    "IB_CLIENT_ID": "int",
    "PROFIT_TARGET_PCT": "float",
    "STOP_LOSS_PCT": "float",
    "ENTRY_TIMEOUT_POLLS": "int",
    "POLL_SECONDS": "int",
    "LEVELS_FILE": "str",
    "IB_PRICES_FILE": "str",
    "LOG_DIR": "str",
    "MAX_DAILY_LOSS": "float",
    "MAX_OPEN_POSITIONS": "int",
    "MAX_DAILY_TRADES": "int",
    "MAX_POSITION_SIZE": "int",
    "DISCORD_CHANNEL_URL": "str",
    "DISCORD_CHECK_INTERVAL": "int",
    "IB_RECONNECT_DELAY": "int",
    "IB_MAX_RECONNECTS": "int",
    "STALE_PRICE_SECONDS": "int",
}

# Section labels derived from .env.example comments
_SECTIONS: dict[str, list[str]] = {
    "Moomoo": ["MOOMOO_HOST", "MOOMOO_PORT", "TRADING_ENV", "ORDER_QTY"],
    "Interactive Brokers": ["IB_HOST", "IB_PORT", "IB_CLIENT_ID"],
    "Trading Parameters": [
        "PROFIT_TARGET_PCT", "STOP_LOSS_PCT", "ENTRY_TIMEOUT_POLLS", "POLL_SECONDS",
    ],
    "File Paths": ["LEVELS_FILE", "IB_PRICES_FILE", "LOG_DIR"],
    "Risk Management": [
        "MAX_DAILY_LOSS", "MAX_OPEN_POSITIONS", "MAX_DAILY_TRADES", "MAX_POSITION_SIZE",
    ],
    "Discord Scraper": ["DISCORD_CHANNEL_URL", "DISCORD_CHECK_INTERVAL"],
    "IB Bridge": ["IB_RECONNECT_DELAY", "IB_MAX_RECONNECTS"],
    "Stale Price": ["STALE_PRICE_SECONDS"],
}

# Build allowlist from type map
_ALLOWED_KEYS = set(_TYPE_MAP.keys())


def _parse_env_file(path: str) -> list[dict]:
    """Parse .env file preserving comments, blanks, and structure."""
    lines = []
    if not os.path.exists(path):
        return lines

    with open(path, "r", encoding="utf-8") as f:
        for raw in f:
            raw = raw.rstrip("\n")
            # Match KEY=VALUE with optional inline comment
            m = re.match(r"^([A-Z_][A-Z0-9_]*)=(.*)$", raw)
            if m:
                key = m.group(1)
                value_part = m.group(2)
                # Split value from inline comment
                # Be careful: URLs contain # in fragments, but .env comments use # with space before
                if "  #" in value_part:
                    val, comment = value_part.split("  #", 1)
                    val = val.rstrip()
                    comment = "  #" + comment
                elif value_part.startswith("#"):
                    val = ""
                    comment = value_part
                else:
                    val = value_part.rstrip()
                    comment = ""
                lines.append({"type": "kv", "key": key, "value": val, "comment": comment, "raw": raw})
            else:
                lines.append({"type": "other", "raw": raw})
    return lines


def read_settings() -> dict[str, dict[str, str]]:
    """Read .env and return values grouped by section."""
    env_path = ENV_FILE if os.path.exists(ENV_FILE) else ENV_EXAMPLE
    parsed = _parse_env_file(env_path)

    # Build flat dict of current values
    current: dict[str, str] = {}
    for line in parsed:
        if line["type"] == "kv" and line["key"] in _ALLOWED_KEYS:
            current[line["key"]] = line["value"]

    # Group by section
    result: dict[str, dict[str, str]] = {}
    for section, keys in _SECTIONS.items():
        section_vals: dict[str, str] = {}
        for key in keys:
            if key in current:
                section_vals[key] = current[key]
        if section_vals:
            result[section] = section_vals

    return result


def _validate_value(key: str, value: str) -> str | None:
    """Validate a value against its expected type. Returns error string or None."""
    vtype = _TYPE_MAP.get(key)
    if vtype is None:
        return f"Unknown setting: {key}"
    if vtype == "int":
        try:
            int(value)
        except ValueError:
            return f"{key} must be an integer"
    elif vtype == "float":
        try:
            float(value)
        except ValueError:
            return f"{key} must be a number"
    return None


def write_settings(updates: dict[str, str]) -> list[str]:
    """Update .env with new values. Returns list of errors (empty on success)."""
    errors = []

    # Validate all values first
    for key, value in updates.items():
        if key not in _ALLOWED_KEYS:
            errors.append(f"Key not allowed: {key}")
            continue
        err = _validate_value(key, value)
        if err:
            errors.append(err)

    if errors:
        return errors

    # Ensure .env exists (copy from example if needed)
    if not os.path.exists(ENV_FILE):
        if os.path.exists(ENV_EXAMPLE):
            shutil.copy2(ENV_EXAMPLE, ENV_FILE)
        else:
            # Create minimal .env
            with open(ENV_FILE, "w") as f:
                for key, value in updates.items():
                    f.write(f"{key}={value}\n")
            return []

    # Back up current .env
    shutil.copy2(ENV_FILE, ENV_FILE + ".bak")

    # Parse and update
    parsed = _parse_env_file(ENV_FILE)
    updated_keys = set()

    for line in parsed:
        if line["type"] == "kv" and line["key"] in updates:
            line["value"] = updates[line["key"]]
            updated_keys.add(line["key"])

    # Write atomically
    tmp_path = ENV_FILE + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        for line in parsed:
            if line["type"] == "kv":
                if line["comment"]:
                    f.write(f"{line['key']}={line['value']}{line['comment']}\n")
                else:
                    f.write(f"{line['key']}={line['value']}\n")
            else:
                f.write(line["raw"] + "\n")

        # Append any new keys not already in .env
        for key in updates:
            if key not in updated_keys:
                f.write(f"{key}={updates[key]}\n")

    os.rename(tmp_path, ENV_FILE)
    return []
