"""
OKX bar-parameter probe — find the exact candle interval string that works.

Run with: python3 probe_bar.py
"""

import requests

BASE = "https://www.okx.com"

# OKX documents these bar sizes; casing matters. Test which work for our instruments.
candidates = ["1H", "2H", "4H", "6H", "8H", "12H", "1D", "1Hutc", "6Hutc", "12Hutc"]

print("Testing which 'bar' values OKX accepts for BTC-USDT-SWAP candles:\n")
for bar in candidates:
    try:
        r = requests.get(f"{BASE}/api/v5/market/candles",
                         params={"instId": "BTC-USDT-SWAP", "bar": bar, "limit": 2},
                         timeout=10)
        d = r.json()
        code = d.get("code")
        n = len(d.get("data", []))
        status = "OK - data returned" if code == "0" and n else f"code {code}: {d.get('msg')}"
        print(f"  bar={bar:8}  {status}")
    except Exception as e:
        print(f"  bar={bar:8}  ERR {type(e).__name__}")

print("\nAlso testing the history-candles endpoint (longer history):")
for bar in ["4H", "6H", "8H", "12H", "1D"]:
    try:
        r = requests.get(f"{BASE}/api/v5/market/history-candles",
                         params={"instId": "BTC-USDT-SWAP", "bar": bar, "limit": 2},
                         timeout=10)
        d = r.json()
        code = d.get("code")
        n = len(d.get("data", []))
        status = "OK - data returned" if code == "0" and n else f"code {code}: {d.get('msg')}"
        print(f"  bar={bar:8}  {status}")
    except Exception as e:
        print(f"  bar={bar:8}  ERR {type(e).__name__}")

print("\nPaste this output — I'll build the pipeline using whichever bar values work.")
