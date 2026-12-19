# Crypto Funding-Rate Basis — A Cost-Honest Research Pipeline

**Live demo: [crypto-basis.vercel.app](https://crypto-basis.vercel.app/)**: a carry-vs-cost calculator, the funding-vs-cost frontier, and the backtest engine trading on labelled synthetic paths.

A research pipeline that asks a specific question about one of crypto's most-cited "market-neutral yield" strategies — the funding-rate basis trade — and answers it honestly: **does the carry survive real transaction costs?**

The short answer, on real data from the current regime: **no.** The longer answer is more interesting, and it's the point of the project.

---

## The strategy

Crypto perpetual swaps have no expiry, so exchanges use a **funding rate** — a payment every 8 hours between longs and shorts — to keep the perpetual's price tethered to spot. When the market is over-leveraged long (the usual state), funding is positive and longs pay shorts.

The **basis trade** harvests this: go **long spot + short perpetual** when funding is positive. Your price exposure to the asset cancels (market-neutral), but you collect the funding payment every 8 hours. It's the crypto version of cash-and-carry, and it's widely pitched as "delta-neutral yield."

The catch, and the entire subject of this project: harvesting that carry means trading **four legs per round trip** (buy spot + sell perp to enter, sell spot + buy perp to exit), each paying fees and slippage — and funding can flip negative while you hold. Whether the carry survives those frictions is an empirical question most write-ups skip.

---

## What this pipeline does

Four components, built to answer the cost question rigorously and without fooling myself.

### 1. Data (`data_pipeline.py`) — real OKX data
Pulls real funding-rate history and spot/perp prices from OKX's public API, aligns 4H prices to the 8h funding grid, and computes the realized basis. Confirms the mechanism: basis and funding are positively correlated across all five assets (BTC, ETH, SOL, DOGE, XRP) — when the perp trades rich to spot, funding rises to pull it back.

The empirical reality of the current (2026) regime: gross annualized funding of just **0.3%–4.4%** across majors. The "15–30% yield" of crypto lore is a bull-market artifact; this is what a normal regime looks like.

### 2. Signal (`signal.py`) — selection + the break-even frontier
Builds a selective position signal — hold the trade only where funding is high *and* persistent enough to plausibly beat costs — with strict **no-lookahead discipline** (the position decided using data through time *t* earns the funding realized at *t+1*).

The key output is the **break-even cost frontier**:

![Break-even frontier](images/fig1_frontier.png)

At realistic taker costs (0.2–0.4% round trip) the signal never fires — nothing clears. It only switches on once execution costs fall below ~0.10%, and becomes broadly active only below ~0.05% (maker-rebate / low-slippage territory).

### 3. Backtest (`backtest.py`) — full four-leg cost accounting, real data
An event-driven forward walk that charges every real friction: four-leg fees, per-fill slippage, and realized funding applied **with its true sign** (you pay it when it flips negative). Run across three execution-cost tiers:

![Gross vs net](images/fig3_grossnet.png)

The carry survives only at near-zero (HFT-level) execution. At taker or even maker costs, net return is zero or negative. **The edge is an execution-cost edge** — not a yield available to anyone paying taker fees.

### 4. Scenario analysis (`scenario_analysis.py`) — synthetic, clearly labeled
OKX serves only ~95 days of history (all low-funding), so a genuine bull-market window isn't available on real data. Rather than fabricate historical data, this component runs the **same backtest engine** on **synthetic** funding paths at chosen levels — an explicit engine-validation exercise, kept in a separate file and labeled as illustrative throughout.

![Regime dependence](images/fig2_regimes.png)

Holding cost fixed at the realistic taker level, the trade stays unviable in low/moderate funding and turns clearly profitable only once annualized funding exceeds ~60% — the levels crypto saw in 2021. This validates the thesis through the engine itself: **the basis carry is regime-dependent; viability is a race between funding level and execution cost.**

*(The synthetic component also surfaced a real signal-design flaw: at moderately-elevated funding the signal churns — entering and exiting so often that four-leg costs swamp the carry, producing a worse net than lower funding. In production this calls for hysteresis between entry and exit thresholds. The backtest catching a flaw in my own strategy design is exactly what a backtest is for.)*

---

## The finding

**The crypto funding-rate basis trade is real but regime-dependent, and in the current low-funding regime it does not clear realistic transaction costs.** Its viability is a race between funding level and execution cost:

- On real 2026 data, gross funding is thin (0.3–4.4% annualized) and net-of-cost returns are negative at taker fees. The trade only clears below ~0.05% round-trip execution.
- The strategy genuinely works when funding is high (validated through the engine on synthetic bull-market inputs) — but that's a different regime than today's.
- Because the trade is only viable at near-zero execution cost, in a normal regime it is effectively an **HFT / low-latency game** — captured by whoever executes cheapest, not by taker-fee participants running "delta-neutral yield."

That last point is the real conclusion: the popular framing of this trade as accessible passive yield is, at realistic costs in a normal regime, wrong.

---

## On honesty (the point of the project)

- **Real vs synthetic is strictly separated.** Real-data results are in `data_pipeline.py`, `signal.py`, and `backtest.py`. Synthetic scenario analysis is in its own file, labeled as illustrative in the header and on the chart. Nothing synthetic is ever presented as historical.
- **No lookahead.** Positions are decided on past-and-present data and earn future funding, enforced by an explicit one-period shift.
- **Every cost is charged**, on every leg, every time, and funding is applied with its true sign including the intervals it hurt.
- **The Sharpe figures on the short (~50 day) real window are noisy** and inflated by the low volatility of a market-neutral strategy; they should not be annualized literally.

Anyone can produce an equity curve that goes up by ignoring costs and letting the future leak in. The skill is producing research you'd stake capital on — and being able to say clearly when the answer is "this doesn't work here, and here's exactly why."

---

## Running it

```bash
pip install numpy pandas requests matplotlib pytest
python3 data_pipeline.py       # real OKX funding + basis data
python3 signal.py              # signal + break-even cost frontier
python3 backtest.py            # full four-leg-cost backtest (real data)
python3 scenario_analysis.py   # synthetic regime validation (clearly labeled)
```

Note: exchange APIs are geo-restricted in some regions; OKX is used because it is reachable where Binance and Bybit are blocked. If OKX is unavailable on your network, the pipeline will report it clearly.

---

## Tech

Python · NumPy · pandas · requests (OKX v5 public API) · matplotlib. Event-driven backtest, no-lookahead signal construction, four-leg transaction-cost model, regime scenario analysis.

## Interactive explainer

Live at **[crypto-basis.vercel.app](https://crypto-basis.vercel.app/)**. `site/` is a static web page that explains this project interactively, with the core calculations ported to JavaScript and checked against the Python/Excel outputs. Run it locally with `cd site && python3 -m http.server 8000`; `vercel.json` deploys it as a static site.
