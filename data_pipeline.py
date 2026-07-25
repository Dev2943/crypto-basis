"""
Crypto Basis Project — Layer 1: Data & Funding-Rate Foundation (OKX).

Pulls real funding-rate history and spot/perp prices from OKX's public API
(no key required, reachable where Binance/Bybit are geo-blocked), computes the
realized basis, and establishes the empirical facts about funding rates that
the later backtest layers depend on.

OKX funds every 8h; OKX candles support 4H (not 8H), so we pull 4H prices and
align them to the 8h funding grid.

Complete working implementation — read it, run it, understand it.

Run with: python3 data_pipeline.py
"""

import time
import requests
import numpy as np
import pandas as pd

BASE = "https://www.okx.com"
ASSETS = ["BTC", "ETH", "SOL", "DOGE", "XRP"]
FUNDING_INTERVAL_HOURS = 8
INTERVALS_PER_YEAR = 365 * 24 / FUNDING_INTERVAL_HOURS   # 1095


# ============================================================
# DATA PULLS  (OKX v5 public endpoints)
# ============================================================
def get_funding_history(inst_id, pages=3):
    """Funding-rate history for a swap instrument (e.g. 'BTC-USDT-SWAP').

    OKX returns up to 100 rows per call, newest first. We page backward using
    the 'after' timestamp cursor to get more history.
    """
    all_rows = []
    after = None
    for _ in range(pages):
        params = {"instId": inst_id, "limit": 100}
        if after:
            params["after"] = after
        r = requests.get(f"{BASE}/api/v5/public/funding-rate-history",
                         params=params, timeout=15)
        r.raise_for_status()
        rows = r.json().get("data", [])
        if not rows:
            break
        all_rows.extend(rows)
        after = rows[-1]["fundingTime"]
        time.sleep(0.2)
    if not all_rows:
        return pd.DataFrame()
    df = pd.DataFrame(all_rows)
    df["fundingTime"] = pd.to_datetime(df["fundingTime"].astype("int64"), unit="ms")
    df["fundingRate"] = df["fundingRate"].astype(float)
    return df[["fundingTime", "fundingRate"]].set_index("fundingTime").sort_index()


def get_candles(inst_id, bar="4H", pages=3):
    """Price candles via history-candles. Returns close prices.

    OKX candle row: [ts, open, high, low, close, vol, volCcy, volCcyQuote, confirm]
    Newest first; page backward with the 'after' cursor.
    """
    all_rows = []
    after = None
    for _ in range(pages):
        params = {"instId": inst_id, "bar": bar, "limit": 100}
        if after:
            params["after"] = after
        r = requests.get(f"{BASE}/api/v5/market/history-candles",
                         params=params, timeout=15)
        r.raise_for_status()
        rows = r.json().get("data", [])
        if not rows:
            break
        all_rows.extend(rows)
        after = rows[-1][0]
        time.sleep(0.2)
    if not all_rows:
        return pd.DataFrame()
    df = pd.DataFrame(all_rows, columns=["ts","o","h","l","c","vol","volCcy","volCcyQuote","confirm"])
    df["ts"] = pd.to_datetime(df["ts"].astype("int64"), unit="ms")
    df["price"] = df["c"].astype(float)
    return df[["ts", "price"]].set_index("ts").sort_index()


def build_asset_frame(asset):
    """Assemble funding + spot + perp for one asset, aligned to the funding grid."""
    perp = f"{asset}-USDT-SWAP"
    spot = f"{asset}-USDT"

    funding = get_funding_history(perp)
    perp_px = get_candles(perp, bar="4H").rename(columns={"price": "perp"})
    spot_px = get_candles(spot, bar="4H").rename(columns={"price": "spot"})

    if funding.empty or perp_px.empty or spot_px.empty:
        raise RuntimeError(f"empty data for {asset} "
                           f"(funding={len(funding)}, perp={len(perp_px)}, spot={len(spot_px)})")

    prices = perp_px.join(spot_px, how="inner").sort_index()
    df = pd.merge_asof(funding.sort_index(), prices,
                       left_index=True, right_index=True, direction="backward")
    df = df.dropna()
    df["asset"] = asset
    df["basis_pct"] = (df["perp"] - df["spot"]) / df["spot"] * 100
    return df


# ============================================================
# EMPIRICAL ANALYSIS
# ============================================================
def summarize_funding(frames):
    print("=" * 74)
    print("FUNDING-RATE EMPIRICAL PROFILE  (real OKX data, 8h intervals)")
    print("=" * 74)
    print(f"  {'Asset':<6}{'N':>5}{'Mean/8h':>10}{'Annualized':>12}"
          f"{'% Positive':>12}{'Std/8h':>10}{'Max/8h':>9}{'Min/8h':>9}")
    for asset, df in frames.items():
        f = df["fundingRate"]
        mean_8h = f.mean()
        print(f"  {asset:<6}{len(f):>5}{mean_8h*100:>9.4f}%{mean_8h*INTERVALS_PER_YEAR*100:>11.2f}%"
              f"{(f>0).mean()*100:>11.1f}%{f.std()*100:>9.4f}%{f.max()*100:>8.3f}%{f.min()*100:>8.3f}%")
    print("\n  Annualized = mean 8h funding x 1095. This is the GROSS carry from a")
    print("  long-spot / short-perp position, before any costs. % Positive = how often")
    print("  the carry-collecting (short-perp) side is the one being paid.")


def summarize_basis(frames):
    print("\n" + "=" * 74)
    print("BASIS PROFILE  (perp vs spot price)")
    print("=" * 74)
    print(f"  {'Asset':<6}{'Mean basis':>12}{'Std':>10}{'Max':>9}{'Min':>9}{'Corr(basis,funding)':>22}")
    for asset, df in frames.items():
        b = df["basis_pct"]
        corr = df["basis_pct"].corr(df["fundingRate"])
        print(f"  {asset:<6}{b.mean():>11.4f}%{b.std():>9.4f}%{b.max():>8.3f}%{b.min():>8.3f}%{corr:>22.3f}")
    print("\n  Positive corr(basis, funding) confirms the tether: perp above spot ->")
    print("  funding turns positive to pull it back. This is the mechanism working.")


def carry_vs_cost_teaser(frames):
    print("\n" + "=" * 74)
    print("GROSS CARRY vs A ROUGH COST HURDLE  (the question the project answers)")
    print("=" * 74)
    ROUND_TRIP_COST_PCT = 0.40
    print(f"  Assumed all-in round-trip cost: {ROUND_TRIP_COST_PCT:.2f}%  (stylized; Layer 3 models it properly)")
    print(f"  {'Asset':<6}{'Gross/day':>11}{'Days to clear cost':>20}{'Gross/yr':>11}")
    for asset, df in frames.items():
        daily = df["fundingRate"].mean() * (24 / FUNDING_INTERVAL_HOURS)
        days = ROUND_TRIP_COST_PCT / 100 / daily if daily > 0 else float("inf")
        print(f"  {asset:<6}{daily*100:>10.4f}%{days:>19.1f}{daily*365*100:>10.2f}%")
    print("\n  'Days to clear cost' = holding period just to break even on round-trip")
    print("  cost. If funding flips negative before then, the trade loses. That fragility")
    print("  is the whole point — Layer 3 quantifies it honestly.")


# ============================================================
# MAIN
# ============================================================
if __name__ == "__main__":
    print("Pulling real funding + price data from OKX public API...")
    print(f"Assets: {', '.join(ASSETS)}   Funding: 8h   Prices: 4H aligned\n")

    frames = {}
    for asset in ASSETS:
        try:
            df = build_asset_frame(asset)
            frames[asset] = df
            span = f"{df.index.min().date()} to {df.index.max().date()}"
            print(f"  {asset}: {len(df)} funding rows aligned with price  ({span})")
        except Exception as e:
            print(f"  {asset}: FAILED - {type(e).__name__}: {e}")

    if not frames:
        print("\nNo data pulled. Paste this output and I'll adjust.")
        raise SystemExit(1)

    print()
    summarize_funding(frames)
    summarize_basis(frames)
    carry_vs_cost_teaser(frames)

    combined = pd.concat(frames.values())
    combined.to_csv("basis_data.csv")
    print("\n" + "=" * 74)
    print(f"Saved {len(combined)} rows to basis_data.csv for the backtest layers.")
    print("=" * 74)
