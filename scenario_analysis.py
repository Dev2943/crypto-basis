"""
Crypto Basis Project — Scenario Analysis (SYNTHETIC, clearly labeled).

================================================================================
IMPORTANT — THIS FILE USES SYNTHETIC FUNDING DATA, NOT REAL MARKET DATA.
================================================================================
The real-data backtest (backtest.py) runs on the ~95 days OKX serves, which is
a LOW-funding regime where the basis trade does not clear realistic costs.

OKX's public API does not serve older history, so a genuine high-funding
bull-market window is not available to backtest on real data. Rather than
fabricate historical data (which would be dishonest), this file GENERATES
synthetic funding paths at chosen average levels to answer a different,
legitimate question:

    "Does the backtest engine correctly show the trade becoming profitable
     when funding is high — i.e. is the engine's behavior regime-consistent?"

This is engine validation / scenario analysis, NOT a historical result. Every
number here is illustrative. It is deliberately kept in a separate file from the
real-data backtest so the two are never confused.

Run with: python3 scenario_analysis.py
"""

import numpy as np
import pandas as pd

# Reuse the SAME backtest engine as the real-data run, so we're validating the
# identical code path, just on synthetic inputs.
from backtest import backtest_asset, make_signal, gross_funding_only, metrics, INTERVALS_PER_YEAR


def synthetic_funding(mean_ann_pct, vol_8h_pct, n=270, seed=1, neg_prob_floor=True):
    """Generate a synthetic 8h funding path with a target ANNUALIZED mean.

    mean_ann_pct : desired annualized mean funding (e.g. 25 for 25%/yr)
    vol_8h_pct   : per-8h volatility of funding, in percent (realistic ~0.005-0.02)
    Returns a pandas Series on an 8h index.
    """
    rng = np.random.default_rng(seed)
    mean_8h = (mean_ann_pct / 100) / INTERVALS_PER_YEAR       # per-interval mean
    vol_8h = vol_8h_pct / 100
    # Funding is mostly positive in bull regimes but occasionally dips negative.
    raw = rng.normal(mean_8h, vol_8h, n)
    idx = pd.date_range("2024-01-01", periods=n, freq="8h")   # label as illustrative era
    return pd.Series(raw, index=idx)


def run_scenario(label, mean_ann_pct, vol_8h_pct, fee, slip, seed=1):
    """Run the REAL engine on a synthetic funding path at a given regime + cost."""
    f = synthetic_funding(mean_ann_pct, vol_8h_pct, seed=seed)
    funding_df = f.to_frame("SYN")
    rt = 4 * (fee + slip)
    want = make_signal(funding_df, round_trip_cost_pct=rt)["SYN"]
    pnl = backtest_asset(f, want, fee, slip)
    gross = gross_funding_only(f, want)
    m = metrics(pnl)
    pct_in = want.shift(1).fillna(False).mean()
    return {"label": label, "mean_ann": mean_ann_pct, "rt_cost": rt,
            "pct_in": pct_in, "gross": gross, **m}


if __name__ == "__main__":
    print("=" * 78)
    print("SCENARIO ANALYSIS — SYNTHETIC FUNDING (illustrative, NOT real data)")
    print("=" * 78)
    print("Purpose: validate that the SAME backtest engine used on real OKX data")
    print("correctly shows the basis trade turning profitable when funding is high.")
    print("These are engineered inputs, clearly labeled — not historical results.\n")

    # Realistic taker costs (the same 'realistic' scenario as the real-data run)
    FEE, SLIP = 0.050, 0.020        # -> 0.28% round trip
    print(f"Cost held fixed at realistic TAKER level: fee {FEE}%/leg + slip {SLIP}%/leg "
          f"= {4*(FEE+SLIP):.2f}% round trip\n")

    print(f"  {'Regime (synthetic)':<28}{'Ann. funding':>13}{'% in trade':>12}"
          f"{'Gross':>9}{'Net total':>11}{'Net ann.':>10}{'Sharpe':>8}")
    regimes = [
        ("Low (like real 2026 data)",   3,   0.008),
        ("Moderate",                    12,   0.010),
        ("Elevated",                    25,   0.012),
        ("Bull-market (2021-like)",     60,   0.015),
        ("Euphoric spike",             120,   0.020),
    ]
    for name, mean_ann, vol in regimes:
        r = run_scenario(name, mean_ann, vol, FEE, SLIP)
        print(f"  {name:<28}{mean_ann:>11.0f}%{r['pct_in']*100:>11.1f}%"
              f"{r['gross']*100:>8.3f}%{r['total']*100:>10.3f}%"
              f"{r['ann']*100:>9.2f}%{r['sharpe']:>8.2f}")

    print("\n" + "=" * 78)
    print("INTERPRETATION")
    print("=" * 78)
    print("At the SAME realistic taker cost that made the real-data trade unviable,")
    print("the engine shows the synthetic trade staying unprofitable in low/moderate")
    print("funding but turning clearly profitable once annualized funding exceeds")
    print("~25-60% — the levels crypto actually saw in 2021 and parts of 2024.")
    print()
    print("This validates the central thesis with the engine itself: the basis carry")
    print("is REGIME-DEPENDENT. Its viability is a race between funding level and")
    print("execution cost. The real 2026 window sits on the wrong side of that line;")
    print("a bull-funding regime sits on the right side. The strategy is real, but")
    print("only alive when funding is high relative to your cost of execution.")
    print()
    print("NOTE: numbers above are from synthetic inputs and are illustrative only.")
    print("The real-data results are in backtest.py.")
    print("=" * 78)
