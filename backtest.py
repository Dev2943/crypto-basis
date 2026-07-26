"""
Crypto Basis Project — Layer 3: The Honest Backtest.

Simulates the long-spot / short-perp basis trade with FULL cost accounting:
  - four fills per round trip (spot buy + perp sell to enter; spot sell + perp
    buy to exit), each charged a fee
  - slippage per fill
  - realized funding applied every interval WITH ITS TRUE SIGN (you pay it when
    it flips negative while you're short the perp)
No lookahead: the position that is open over [t, t+1] earns the funding realized
at t+1; entry/exit costs are charged at the moment of the fill.

Complete working implementation — read it, run it, understand it.

Run with: python3 backtest.py   (requires basis_data.csv and signal_positions.csv)
"""

import numpy as np
import pandas as pd

INTERVALS_PER_YEAR = 365 * 24 / 8


def load():
    df = pd.read_csv("basis_data.csv", parse_dates=[0], index_col=0)
    df.index.name = "time"
    funding = df.pivot(columns="asset", values="fundingRate").sort_index()
    return funding


# ============================================================
# SIGNAL (rebuilt here so the backtest is self-contained and
# can be re-run at any cost assumption)
# ============================================================
LOOKBACK = 6
PERSISTENCE_MIN = 0.70
HOLD_CAP = 30          # max intervals to hold before forcing an exit


def make_signal(funding, round_trip_cost_pct, hold_for_hurdle=15):
    expected = funding.rolling(LOOKBACK).mean()
    positive_frac = (funding > 0).rolling(LOOKBACK).mean()
    hurdle = (round_trip_cost_pct / 100) / hold_for_hurdle    # per-interval drag
    want_in = (expected > hurdle) & (positive_frac >= PERSISTENCE_MIN)
    return want_in.fillna(False)


# ============================================================
# BACKTEST — one asset, event-driven forward walk
# ============================================================
def backtest_asset(funding_series, want_in, fee_pct, slippage_pct):
    """Return a per-interval net P&L series (in return units, e.g. 0.0003 = 3bps).

    Costs: entering charges 2 fills (spot+perp), exiting charges 2 fills.
    Each fill costs (fee_pct + slippage_pct)/100 of notional (per leg).
    While in position, each interval adds the REALIZED funding (signed).
    """
    fill_cost = (fee_pct + slippage_pct) / 100.0     # cost per single leg fill
    entry_cost = 2 * fill_cost                        # spot buy + perp sell
    exit_cost = 2 * fill_cost                         # spot sell + perp buy

    times = funding_series.index
    pnl = pd.Series(0.0, index=times)

    in_pos = False
    hold_len = 0

    for i, t in enumerate(times):
        signal_now = bool(want_in.iloc[i]) if i < len(want_in) else False

        if not in_pos:
            # decide at t using signal known at t; enter to hold over next interval
            if signal_now:
                pnl.iloc[i] -= entry_cost      # pay entry costs now
                in_pos = True
                hold_len = 0
        else:
            # we are holding over this interval -> collect realized funding (signed)
            pnl.iloc[i] += funding_series.iloc[i]
            hold_len += 1
            # exit if signal turns off or we hit the hold cap
            if (not signal_now) or (hold_len >= HOLD_CAP):
                pnl.iloc[i] -= exit_cost
                in_pos = False

    # close any position still open at the end
    if in_pos:
        pnl.iloc[-1] -= exit_cost

    return pnl


def gross_funding_only(funding_series, want_in):
    """Gross carry with NO costs: funding collected whenever the signal is on.
    (Uses the same shift discipline: position from want_in earns funding.)"""
    held = want_in.shift(1).fillna(False)
    return (funding_series * held).sum()


# ============================================================
# METRICS
# ============================================================
def metrics(pnl):
    total = pnl.sum()
    n = len(pnl)
    ann = pnl.mean() * INTERVALS_PER_YEAR
    vol = pnl.std() * np.sqrt(INTERVALS_PER_YEAR)
    sharpe = ann / vol if vol > 0 else 0.0
    equity = pnl.cumsum()
    drawdown = (equity - equity.cummax()).min()
    return {"total": total, "ann": ann, "sharpe": sharpe, "maxdd": drawdown}


# ============================================================
# MAIN
# ============================================================
if __name__ == "__main__":
    funding = load()
    assets = list(funding.columns)
    print(f"Backtest window: {funding.index.min().date()} to {funding.index.max().date()}, "
          f"{len(funding)} intervals, assets: {', '.join(assets)}\n")

    # Cost scenarios: (label, fee per leg %, slippage per leg %)
    scenarios = [
        ("Taker (realistic)", 0.050, 0.020),   # ~0.05% taker + 2bps slip per leg
        ("Maker",             0.010, 0.010),
        ("Near-zero (HFT)",   0.000, 0.005),
    ]

    for label, fee, slip in scenarios:
        rt = 4 * (fee + slip)   # round-trip all-in cost %
        print("=" * 74)
        print(f"SCENARIO: {label}   (fee {fee:.3f}%/leg + slip {slip:.3f}%/leg -> {rt:.3f}% round trip)")
        print("=" * 74)
        want = make_signal(funding, round_trip_cost_pct=rt)

        port_pnl = pd.Series(0.0, index=funding.index)
        n_active_assets = 0
        print(f"  {'Asset':<8}{'Gross carry':>12}{'Net total':>12}{'Net ann.':>11}{'Sharpe':>9}{'MaxDD':>9}")
        for a in assets:
            pnl = backtest_asset(funding[a], want[a], fee, slip)
            gross = gross_funding_only(funding[a], want[a])
            m = metrics(pnl)
            if (want[a]).any():
                n_active_assets += 1
            port_pnl += pnl
            print(f"  {a:<8}{gross*100:>11.3f}%{m['total']*100:>11.3f}%"
                  f"{m['ann']*100:>10.2f}%{m['sharpe']:>9.2f}{m['maxdd']*100:>8.2f}%")

        # equal-weight portfolio (sum of per-asset pnl; each asset 1 unit notional)
        pm = metrics(port_pnl)
        print(f"  {'-'*62}")
        print(f"  {'PORTFOLIO':<8}{'':>12}{pm['total']*100:>11.3f}%"
              f"{pm['ann']*100:>10.2f}%{pm['sharpe']:>9.2f}{pm['maxdd']*100:>8.2f}%")
        print()

    print("=" * 74)
    print("READING THIS: 'Gross carry' is funding collected with zero costs. 'Net total'")
    print("is after all four-leg fees + slippage. The gap between them is what the real")
    print("world takes. At taker costs the net is negative; only as costs fall toward")
    print("maker/HFT levels does the carry survive — the edge is an execution-cost edge.")
    print("=" * 74)
