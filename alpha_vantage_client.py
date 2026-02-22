import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

AV_KEY = os.getenv("ALPHAVANTAGE_API_KEY", "").strip()
if not AV_KEY:
    raise SystemExit("Chybí ALPHAVANTAGE_API_KEY v .env")

AV_BASE = "https://www.alphavantage.co/query"

# FAKT: Free Alpha Vantage mívá přísné limity, proto dáváme bezpečný delay.
_MIN_DELAY_SEC = 12.5
_last_call_ts = 0.0


def _throttle():
    global _last_call_ts
    now = time.time()
    wait = (_last_call_ts + _MIN_DELAY_SEC) - now
    if wait > 0:
        time.sleep(wait)
    _last_call_ts = time.time()


def global_quote(symbol: str) -> dict:
    _throttle()
    params = {"function": "GLOBAL_QUOTE", "symbol": symbol, "apikey": AV_KEY}
    r = requests.get(AV_BASE, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()

    # AlphaVantage při limitu často vrací Note/Information
    if "Note" in data or "Information" in data:
        raise RuntimeError(f"AlphaVantage limit/info: {data}")

    return data


def time_series_daily(symbol: str, adjusted: bool = True, outputsize: str = "compact") -> dict:
    _throttle()
    fn = "TIME_SERIES_DAILY_ADJUSTED" if adjusted else "TIME_SERIES_DAILY"
    params = {"function": fn, "symbol": symbol, "apikey": AV_KEY, "outputsize": outputsize}
    r = requests.get(AV_BASE, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()

    if "Note" in data or "Information" in data:
        raise RuntimeError(f"AlphaVantage limit/info: {data}")

    return data
