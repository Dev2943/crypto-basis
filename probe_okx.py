"""
OKX API probe — testing if OKX is reachable where Binance/Bybit are blocked.

Run with: python3 probe_okx.py
"""

import requests
import json

BASE = "https://www.okx.com"

print("Testing OKX v5 public API reachability...\n")

# 1. Funding rate history
print("=" * 60)
print("1. FUNDING HISTORY  (BTC-USDT-SWAP)")
print("=" * 60)
try:
    r = requests.get(f"{BASE}/api/v5/public/funding-rate-history",
                     params={"instId": "BTC-USDT-SWAP", "limit": 3},
                     timeout=15)
    print(f"HTTP status: {r.status_code}")
    try:
        d = r.json()
        print(f"code: {d.get('code')}   msg: {d.get('msg')}")
        rows = d.get("data", [])
        if rows:
            print("First funding row (exact field names):")
            print(json.dumps(rows[0], indent=2))
    except Exception:
        print("Body (not JSON):", r.text[:200])
except Exception as e:
    print(f"FAILED: {type(e).__name__}: {e}")

# 2. Perp candles
print("\n" + "=" * 60)
print("2. PERP CANDLES  (BTC-USDT-SWAP, 8h bars)")
print("=" * 60)
try:
    r = requests.get(f"{BASE}/api/v5/market/candles",
                     params={"instId": "BTC-USDT-SWAP", "bar": "8H", "limit": 3},
                     timeout=15)
    print(f"HTTP status: {r.status_code}")
    try:
        d = r.json()
        print(f"code: {d.get('code')}   msg: {d.get('msg')}")
        rows = d.get("data", [])
        if rows:
            print("First candle [ts, o, h, l, c, vol, volCcy, volCcyQuote, confirm]:")
            print(json.dumps(rows[0], indent=2))
    except Exception:
        print("Body (not JSON):", r.text[:200])
except Exception as e:
    print(f"FAILED: {type(e).__name__}: {e}")

# 3. Spot candles
print("\n" + "=" * 60)
print("3. SPOT CANDLES  (BTC-USDT)")
print("=" * 60)
try:
    r = requests.get(f"{BASE}/api/v5/market/candles",
                     params={"instId": "BTC-USDT", "bar": "8H", "limit": 3},
                     timeout=15)
    print(f"HTTP status: {r.status_code}")
    try:
        d = r.json()
        print(f"code: {d.get('code')}   msg: {d.get('msg')}")
        rows = d.get("data", [])
        if rows:
            print("First spot candle:")
            print(json.dumps(rows[0], indent=2))
    except Exception:
        print("Body (not JSON):", r.text[:200])
except Exception as e:
    print(f"FAILED: {type(e).__name__}: {e}")

print("\n" + "=" * 60)
print("All three code:0 with data -> reply and I send the full OKX pipeline.")
print("403 or blocked -> we bundle a realistic sample dataset instead.")
print("=" * 60)
