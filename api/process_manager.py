"""
Subprocess lifecycle management for bot components.
"""

import os
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

COMPONENTS = {
    "bot": {
        "script": os.path.join(PROJECT_ROOT, "trade_moomoo.py"),
        "label": "Trading Bot",
    },
    "bridge": {
        "script": os.path.join(PROJECT_ROOT, "ib_bridge.py"),
        "label": "IB Bridge",
    },
    "scraper": {
        "script": os.path.join(PROJECT_ROOT, "scrape", "discord_scraper.py"),
        "label": "Discord Scraper",
    },
}


@dataclass
class ComponentState:
    process: subprocess.Popen | None = None
    started_at: float | None = None


class ProcessManager:
    """Manages bot/bridge/scraper as subprocesses."""

    def __init__(self) -> None:
        self._components: dict[str, ComponentState] = {
            name: ComponentState() for name in COMPONENTS
        }

    def start(self, name: str) -> dict:
        if name not in COMPONENTS:
            return {"ok": False, "error": f"Unknown component: {name}"}

        state = self._components[name]
        if state.process and state.process.poll() is None:
            return {"ok": False, "error": f"{name} is already running (PID {state.process.pid})"}

        script = COMPONENTS[name]["script"]
        try:
            proc = subprocess.Popen(
                [sys.executable, script],
                cwd=PROJECT_ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            state.process = proc
            state.started_at = time.time()
            return {"ok": True, "pid": proc.pid}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def stop(self, name: str) -> dict:
        if name not in COMPONENTS:
            return {"ok": False, "error": f"Unknown component: {name}"}

        state = self._components[name]
        if not state.process or state.process.poll() is not None:
            state.process = None
            state.started_at = None
            return {"ok": False, "error": f"{name} is not running"}

        pid = state.process.pid
        try:
            os.killpg(os.getpgid(pid), signal.SIGTERM)
        except ProcessLookupError:
            pass

        try:
            state.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(pid), signal.SIGKILL)
                state.process.wait(timeout=2)
            except Exception:
                pass

        state.process = None
        state.started_at = None
        return {"ok": True, "pid": pid}

    def status(self, name: str) -> dict:
        if name not in COMPONENTS:
            return {"name": name, "running": False, "error": "Unknown component"}

        state = self._components[name]
        if state.process and state.process.poll() is None:
            uptime = time.time() - (state.started_at or time.time())
            return {
                "name": name,
                "label": COMPONENTS[name]["label"],
                "running": True,
                "pid": state.process.pid,
                "uptime_seconds": round(uptime, 1),
            }

        # Process exited or never started
        if state.process:
            state.process = None
            state.started_at = None

        return {
            "name": name,
            "label": COMPONENTS[name]["label"],
            "running": False,
            "pid": None,
            "uptime_seconds": 0,
        }

    def status_all(self) -> list[dict]:
        return [self.status(name) for name in COMPONENTS]

    def tail_logs(self, name: str, n: int = 100) -> list[str]:
        """Read last N lines from today's log file."""
        from datetime import datetime

        log_dir = os.path.join(PROJECT_ROOT, "trade_outputs")
        log_file = os.path.join(log_dir, f"bot_{datetime.now().strftime('%Y%m%d')}.log")

        if not os.path.exists(log_file):
            return []

        try:
            with open(log_file, "r", encoding="utf-8") as f:
                lines = f.readlines()
            return [line.rstrip("\n") for line in lines[-n:]]
        except Exception:
            return []

    def shutdown_all(self) -> None:
        for name in COMPONENTS:
            state = self._components[name]
            if state.process and state.process.poll() is None:
                self.stop(name)
