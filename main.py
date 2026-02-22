print("START main.py")
import os
import json
import time
import base64
from datetime import datetime
from pathlib import Path

import requests
from dotenv import load_dotenv
from alpha_vantage_client import global_quote


#config

load_dotenv()

MODE = os.getenv("T212_MODE", "live").lower()
API_KEY = os.getenv("T212_API_KEY", "").strip()
API_SECRET = os.getenv("T212_API_SECRET", "").strip()

if not API_KEY:
    raise SystemError("chybí API_KEY v .env")

BASE_URL = "https://live.trading212.com/api/v0" if MODE == "live" else "https://demo.trading212.com/api/v0"

# Trading212 používá pro Public API hlavičku Authorization: Bearer <token>  
credentials = f"{API_KEY}:{API_SECRET}"
encoded_credentials = base64.b64encode(credentials.encode()).decode()

HEADERS = {
    "Authorization": f"Basic {encoded_credentials}",
    "Content-Type": "application/json",
    "User-Agent": "trading-agent-local/0.1",
}


DATA_DIR = Path("data")
REPORTS_DIR = Path("reports")
LOGS_DIR = Path("logs")
for d in (DATA_DIR, REPORTS_DIR, LOGS_DIR):
    d.mkdir(parents=True, exist_ok=True)


# -------------------------
# Helpers
# -------------------------
def t212_get(path: str, min_delay_sec: float = 0.0):
    """GET request with basic rate-limit friendliness."""
    if min_delay_sec > 0:
        time.sleep(min_delay_sec)

    url = f"{BASE_URL}{path}"
    r = requests.get(url, headers=HEADERS, timeout=30)

    # Debug info
    if r.status_code >= 400:
        # Nevyhazuj hned HTML/velké věci, vypiš jen text
        raise RuntimeError(f"HTTP {r.status_code} {url}\nResponse: {r.text[:1000]}")

    return r.json()


def save_json(obj: dict, path: Path):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def now_stamp():
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


# -------------------------
# Main logic
# -------------------------
def main():
    # 1) Account summary (má rate-limit, dáme bezpečnou pauzu)
    summary = t212_get("/equity/account/summary", min_delay_sec=5.0)

    # 2) Positions
    positions = t212_get("/equity/positions")

    # 3) Alpha Vantage enrichment (musí být UVNITŘ main)
    symbols = []
    if isinstance(positions, list):
        for p in positions:
            sym = p.get("ticker") or p.get("instrumentCode") or p.get("symbol")
            if sym:
                symbols.append(sym)

    symbols = list(dict.fromkeys(symbols))  # unique
    top_symbols = symbols[:5]               # kvůli limitům

    alpha_quotes = {}
    for sym in top_symbols:
        try:
            quote = global_quote(sym)
            alpha_quotes[sym] = quote.get("Global Quote", {})
        except Exception as e:
            print(f"Alpha error for {sym}:", e)

    # 4) Snapshot až po Alpha části
    snapshot = {
        "mode": MODE,
        "timestamp": datetime.now().isoformat(),
        "account_summary": summary,
        "positions": positions,
        "alpha_vantage": alpha_quotes,
    }

    stamp = now_stamp()
    snap_path = DATA_DIR / f"snapshot_{stamp}.json"
    save_json(snapshot, snap_path)

    # 5) Report (zatím jednoduchý)
    total_positions = len(positions) if isinstance(positions, list) else "unknown"

    report_lines = []
    report_lines.append(f"# Trading 212 report ({MODE})")
    report_lines.append(f"- Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report_lines.append("")
    report_lines.append("## Positions")
    report_lines.append(f"- count: {total_positions}")
    report_lines.append("")

    report_lines.append("## Alpha Vantage (top symbols)")
    if alpha_quotes:
        for sym, q in alpha_quotes.items():
            price = q.get("05. price", "n/a")
            change_pct = q.get("10. change percent", "n/a")
            report_lines.append(f"- {sym}: {price} ({change_pct})")
    else:
        report_lines.append("- (no data)")

    report_lines.append("")
    report_lines.append("## Files")
    report_lines.append(f"- Snapshot: {snap_path.as_posix()}")

    report_md = "\n".join(report_lines)
    report_path = REPORTS_DIR / f"report_{stamp}.md"
    report_path.write_text(report_md, encoding="utf-8")

    print("✅ Hotovo")
    print("Snapshot:", snap_path)
    print("Report:", report_path)


if __name__ == "__main__":
    main()


    print("END main.py")
