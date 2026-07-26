"""
Bybit API probe — run this FIRST to confirm reachability and see the schema.

Run with: python3 probe_bybit.py
"""

import requests
import json

BASE = "https://api.bybit.com"

print("Testing Bybit v5 public API reachability...\n")

# 1. Funding rate history
print("=" * 60)
print("1. FUNDING HISTORY  (category=linear, BTCUSDT)")
print("=" * 60)
try:
    r = requests.get(f"{BASE}/v5/market/funding/history",
                     params={"category": "linear", "symbol": "BTCUSDT", "limit": 3},
                     timeout=15)
    print(f"HTTP status: {r.status_code}")
    d = r.json()
    print(f"retCode: {d.get('retCode')}   retMsg: {d.get('retMsg')}")
    rows = d.get("result", {}).get("list", [])
    if rows:
        print("First row (this shows us the exact field names):")
        print(json.dumps(rows[0], indent=2))
except Exception as e:
    print(f"FAILED: {type(e).__name__}: {e}")

# 2. Kline (candles) — futures perp
print("\n" + "=" * 60)
print("2. PERP KLINES  (category=linear, BTCUSDT, 8h... testing interval)")
print("=" * 60)
try:
    r = requests.get(f"{BASE}/v5/market/kline",
                     params={"category": "linear", "symbol": "BTCUSDT",
                             "interval": "480", "limit": 3},  # 480 min = 8h
                     timeout=15)
    print(f"HTTP status: {r.status_code}")
    d = r.json()
    print(f"retCode: {d.get('retCode')}   retMsg: {d.get('retMsg')}")
    rows = d.get("result", {}).get("list", [])
    if rows:
        print("First kline row (list format [time, open, high, low, close, volume, turnover]):")
        print(json.dumps(rows[0], indent=2))
except Exception as e:
    print(f"FAILED: {type(e).__name__}: {e}")

# 3. Spot kline
print("\n" + "=" * 60)
print("3. SPOT KLINES  (category=spot, BTCUSDT)")
print("=" * 60)
try:
    r = requests.get(f"{BASE}/v5/market/kline",
                     params={"category": "spot", "symbol": "BTCUSDT",
                             "interval": "480", "limit": 3},
                     timeout=15)
    print(f"HTTP status: {r.status_code}")
    d = r.json()
    print(f"retCode: {d.get('retCode')}   retMsg: {d.get('retMsg')}")
    rows = d.get("result", {}).get("list", [])
    if rows:
        print("First spot kline row:")
        print(json.dumps(rows[0], indent=2))
except Exception as e:
    print(f"FAILED: {type(e).__name__}: {e}")

print("\n" + "=" * 60)
print("If all three show retCode 0 and real data, we're good — reply and I'll")
print("send the full pipeline. If anything failed, paste this whole output.")
print("=" * 60)
