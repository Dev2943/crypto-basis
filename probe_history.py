"""
Probe: how far back does OKX funding history actually go?

We page backward as far as OKX will serve and report the oldest date reached.
This tells us whether a genuine high-funding bull-market window is available.

Run with: python3 probe_history.py
"""

import time
import requests
import pandas as pd

BASE = "https://www.okx.com"
INST = "BTC-USDT-SWAP"

print(f"Paging OKX funding history backward for {INST} as far as it will serve...\n")

all_rows = []
after = None
max_pages = 60          # 60 pages x 100 = up to 6000 funding events (~5.5 years if served)
for page in range(max_pages):
    params = {"instId": INST, "limit": 100}
    if after:
        params["after"] = after
    try:
        r = requests.get(f"{BASE}/api/v5/public/funding-rate-history",
                         params=params, timeout=15)
        rows = r.json().get("data", [])
    except Exception as e:
        print(f"  page {page}: ERROR {type(e).__name__}: {e}")
        break
    if not rows:
        print(f"  page {page}: empty — OKX served no more history.")
        break
    all_rows.extend(rows)
    after = rows[-1]["fundingTime"]
    oldest = pd.to_datetime(int(rows[-1]["fundingTime"]), unit="ms")
    if page % 5 == 0 or page < 3:
        print(f"  page {page:>2}: {len(all_rows):>4} rows so far, oldest = {oldest.date()}")
    time.sleep(0.15)

if all_rows:
    df = pd.DataFrame(all_rows)
    df["fundingTime"] = pd.to_datetime(df["fundingTime"].astype("int64"), unit="ms")
    df["fundingRate"] = df["fundingRate"].astype(float)
    df = df.set_index("fundingTime").sort_index()
    print("\n" + "=" * 60)
    print(f"TOTAL: {len(df)} funding events")
    print(f"Range: {df.index.min().date()} to {df.index.max().date()}")
    print(f"Span:  {(df.index.max() - df.index.min()).days} days")
    print("=" * 60)
    # Show funding by rough era so we can spot a high-funding window
    print("\nMean 8h funding by quarter (looking for a hot regime):")
    q = df["fundingRate"].resample("QE").agg(["mean", "max", "count"])
    for idx, row in q.iterrows():
        ann = row["mean"] * 1095 * 100
        print(f"  {idx.date()}  mean {row['mean']*100:>8.4f}%/8h  "
              f"(ann {ann:>6.1f}%)  max {row['max']*100:>6.3f}%  n={int(row['count'])}")
    print("\nIf you see a quarter with annualized mean >15-20%, that's a bull-regime")
    print("window we can backtest. If history stops recently, we adapt.")
else:
    print("\nNo history returned at all.")
