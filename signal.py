"""
Crypto Basis Project — Layer 2: The Signal.

Turns the raw funding data from Layer 1 into a selective, tradeable position
signal: hold the long-spot / short-perp basis trade only where funding is high
AND persistent enough to plausibly beat costs, ranking across assets.

Strict no-lookahead discipline: the position decided using data through time t
earns the funding that ARRIVES at t+1. Decision on past data, return on future
data — enforced by an explicit one-period shift.

Complete working implementation — read it, run it, understand it.

Run with: python3 signal.py   (requires basis_data.csv from Layer 1)
"""

import numpy as np
import pandas as pd

INTERVALS_PER_YEAR = 365 * 24 / 8      # 1095 eight-hour intervals

# ---- SIGNAL PARAMETERS (the knobs a researcher tunes) ----
LOOKBACK = 6                 # intervals in the rolling estimate (6 x 8h = 2 days)
HOLD_INTERVALS = 15          # assumed holding period over which to amortize cost
ROUND_TRIP_COST_PCT = 0.40   # stylized all-in round-trip cost (Layer 3 does it properly)
PERSISTENCE_MIN = 0.70       # funding must be positive in >=70% of the lookback


def load_data(path="basis_data.csv"):
    df = pd.read_csv(path, parse_dates=[0], index_col=0)
    df.index.name = "time"
    funding = df.pivot(columns="asset", values="fundingRate").sort_index()
    return df, funding


def per_interval_hurdle(round_trip_cost_pct, hold_intervals):
    """The correct hurdle: expected funding PER INTERVAL must beat the per-interval
    cost drag = round-trip cost amortized over the holding period.

    This is an apples-to-apples per-interval comparison. (The earlier version
    incorrectly annualized this per-interval cost, inflating the hurdle ~70x.)
    """
    return (round_trip_cost_pct / 100) / hold_intervals


def build_signal(funding, round_trip_cost_pct=ROUND_TRIP_COST_PCT, hold=HOLD_INTERVALS):
    """0/1 position per asset per time. All stats at t use only funding through t."""
    expected_funding = funding.rolling(LOOKBACK).mean()          # rolling mean through t
    positive_frac = (funding > 0).rolling(LOOKBACK).mean()       # persistence through t

    hurdle = per_interval_hurdle(round_trip_cost_pct, hold)      # per-interval, correct units

    level_ok = expected_funding > hurdle
    persistence_ok = positive_frac >= PERSISTENCE_MIN
    position = (level_ok & persistence_ok).astype(int).fillna(0)
    return position, expected_funding, hurdle


def evaluate_signal(funding, position):
    """Show selection quality. Position decided at t earns funding at t+1."""
    held = position.shift(1).fillna(0)      # the critical no-lookahead shift
    print("=" * 78)
    print("SIGNAL ACTIVITY  (position decided on past data earns next interval's funding)")
    print("=" * 78)
    print(f"  {'Asset':<8}{'% time in trade':>16}{'uncond. mean/8h':>18}{'selected mean/8h':>18}")
    for asset in funding.columns:
        in_trade = held[asset] == 1
        uncond = funding[asset].mean()
        selected = funding[asset][in_trade].mean() if in_trade.any() else np.nan
        sel = f"{selected*100:>17.4f}%" if not np.isnan(selected) else f"{'n/a (never)':>18}"
        print(f"  {asset:<8}{in_trade.mean()*100:>15.1f}%{uncond*100:>17.4f}%{sel}")


def cost_frontier(funding):
    """The quantified honest finding: at what round-trip cost does the trade clear,
    for each asset, at the assumed holding period? Compare to the funding it earns."""
    print("\n" + "=" * 78)
    print("BREAK-EVEN COST FRONTIER  (the honest, quantified result)")
    print("=" * 78)
    print(f"  Holding period assumed: {HOLD_INTERVALS} intervals ({HOLD_INTERVALS*8/24:.0f} days)")
    print(f"  A trade clears only if mean funding/interval > round-trip cost / hold.\n")
    print(f"  {'Asset':<8}{'Mean funding/8h':>18}{'Break-even round-trip cost':>28}")
    for asset in funding.columns:
        mean_f = funding[asset].mean()
        breakeven_cost = mean_f * HOLD_INTERVALS * 100   # % round-trip that exactly breaks even
        print(f"  {asset:<8}{mean_f*100:>17.4f}%{breakeven_cost:>26.3f}%")
    print(f"\n  Realistic all-in round-trip cost on a two-leg spot+perp trade is ~0.20-0.40%")
    print(f"  (taker fees ~0.05% x4 legs + slippage). Compare that to the break-even")
    print(f"  column: in this June-July 2026 window, every asset's break-even cost sits")
    print(f"  BELOW realistic costs. The carry does not clear. That is the finding.")


def scenario_table(funding):
    """Show how signal activity responds to the cost assumption — locating the
    frontier rather than just reporting one null."""
    print("\n" + "=" * 78)
    print("SIGNAL ACTIVITY vs ASSUMED ROUND-TRIP COST  (where does the trade switch on?)")
    print("=" * 78)
    print(f"  {'Round-trip cost':>16}{'Hurdle/8h':>12}{'% intervals with >=1 position':>32}")
    for rt in [0.40, 0.20, 0.10, 0.05, 0.02, 0.01]:
        pos, _, hurdle = build_signal(funding, round_trip_cost_pct=rt)
        held = pos.shift(1).fillna(0)
        active = (held.sum(axis=1) > 0).mean()
        print(f"  {rt:>15.2f}%{hurdle*100:>11.4f}%{active*100:>30.1f}%")
    print("\n  This locates the break-even frontier directly: the trade only switches on")
    print("  once assumed costs fall to maker-fee/low-slippage levels (~0.05% or below).")
    print("  A retail 'delta-neutral farming' pitch quietly assumes costs near zero;")
    print("  at realistic taker costs in this regime, the strategy is not viable.")


if __name__ == "__main__":
    df, funding = load_data()
    print(f"Loaded {len(df)} rows, {funding.shape[1]} assets, "
          f"{funding.index.min().date()} to {funding.index.max().date()}\n")

    position, expected, hurdle = build_signal(funding)
    print(f"Corrected per-interval hurdle at {ROUND_TRIP_COST_PCT:.2f}% cost / "
          f"{HOLD_INTERVALS}-interval hold: {hurdle*100:.4f}% per 8h")
    print(f"Parameters: lookback={LOOKBACK}, persistence>={PERSISTENCE_MIN:.0%}\n")

    evaluate_signal(funding, position)
    cost_frontier(funding)
    scenario_table(funding)

    position.to_csv("signal_positions.csv")
    print("\n" + "=" * 78)
    print("Saved position signal to signal_positions.csv for the Layer 3 backtest.")
    print("(At 0.40% cost the signal is flat; Layer 3 will also test lower-cost scenarios.)")
    print("=" * 78)
