"""Central settings. Everything can be overridden with environment variables (see .env.example)."""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    """Tiny .env loader so teammates don't need python-dotenv."""
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()

DATA_DIR = Path(os.environ.get("FPS_DATA_DIR", ROOT / "data"))
TENANTS_DIR = DATA_DIR / "tenants"
RFPS_DIR = DATA_DIR / "rfps"
STATE_DIR = Path(os.environ.get("FPS_STATE_DIR", ROOT / ".state"))
CACHE_DIR = Path(os.environ.get("FPS_CACHE_DIR", ROOT / ".cache"))

# Model used for every call. Sonnet 5.5 matches the cost model in the pitch deck ($2 / $10 per MTok).
MODEL = os.environ.get("FPS_MODEL", "claude-sonnet-5-5")
PRICE_IN_PER_MTOK = float(os.environ.get("FPS_PRICE_IN", "2"))
PRICE_OUT_PER_MTOK = float(os.environ.get("FPS_PRICE_OUT", "10"))

# "real" calls the Claude API. "fake" is an offline stub for UI work only (no real inferences).
LLM_MODE = os.environ.get("FPS_LLM", "real").lower()

# Replay cache: identical requests are answered from disk. Saves API credits and makes
# demo recordings repeatable. Set FPS_CACHE=0 to always call the API.
USE_CACHE = os.environ.get("FPS_CACHE", "1") != "0"

# The story's "today". Recency windows are computed from the RFP due date, health checks from this.
TODAY = date.fromisoformat(os.environ.get("FPS_TODAY", "2026-12-09"))

# Anti-rubber-stamping: a key number can't be confirmed until its source has been on screen this long.
MIN_DWELL_MS = int(os.environ.get("FPS_MIN_DWELL_MS", "1200"))

SYNTHETIC_BANNER = "> SYNTHETIC DATA"
