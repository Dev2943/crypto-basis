// Port of signal/backtest logic in backtest.py (make_signal, backtest_asset, gross_funding_only, metrics).
export const INTERVALS_PER_YEAR = 365 * 24 / 8, LOOKBACK = 6, PERSISTENCE_MIN = 0.7, HOLD_CAP = 30;

export function makeSignal(f, rtCostPct, holdForHurdle = 15) {
  const hurdle = rtCostPct / 100 / holdForHurdle, out = new Array(f.length).fill(false);
  for (let i = LOOKBACK - 1; i < f.length; i++) {
    let s = 0, pos = 0; for (let k = i - LOOKBACK + 1; k <= i; k++) { s += f[k]; if (f[k] > 0) pos++; }
    out[i] = s / LOOKBACK > hurdle && pos / LOOKBACK >= PERSISTENCE_MIN;
  }
  return out;
}
export function backtest(f, want, feePct, slipPct) {
  const fill = (feePct + slipPct) / 100, entry = 2 * fill, exit = 2 * fill, pnl = new Array(f.length).fill(0), held = new Array(f.length).fill(false);
  let inPos = false, hold = 0, trades = 0;
  for (let i = 0; i < f.length; i++) {
    const sig = !!want[i];
    if (!inPos) { if (sig) { pnl[i] -= entry; inPos = true; hold = 0; trades++; } }
    else {
      pnl[i] += f[i]; held[i] = true; hold++;
      if (!sig || hold >= HOLD_CAP) { pnl[i] -= exit; inPos = false; }
    }
  }
  if (inPos) pnl[pnl.length - 1] -= exit;
  return { pnl, held, trades };
}
export const grossFunding = (f, want) => f.reduce((s, x, i) => s + (i > 0 && want[i - 1] ? x : 0), 0);
export function metrics(pnl) {
  const n = pnl.length, total = pnl.reduce((a, b) => a + b, 0), m = total / n;
  const sd = Math.sqrt(pnl.reduce((a, b) => a + (b - m) ** 2, 0) / (n - 1)), ann = m * INTERVALS_PER_YEAR, vol = sd * Math.sqrt(INTERVALS_PER_YEAR);
  let eq = 0, peak = 0, dd = 0; const curve = []; for (const x of pnl) { eq += x; peak = Math.max(peak, eq); dd = Math.min(dd, eq - peak); curve.push(eq); }
  return { total, ann, sharpe: vol > 0 ? ann / vol : 0, maxdd: dd, curve };
}
// synthetic_funding: normal draws around the per-interval mean (normals supplied by the caller).
export const synthetic = (meanAnnPct, vol8hPct, n, z) => Array.from({ length: n }, () => meanAnnPct / 100 / INTERVALS_PER_YEAR + (vol8hPct / 100) * z());
