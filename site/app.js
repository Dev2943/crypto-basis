import { $, $$, fmt, pct, usd, slider, seg, chart, legend, setStatus, rng, heat } from './kit.js';
import * as B from './engine.js';

const TIERS = { taker: [0.05, 0.02, 'Taker: 0.05% fee + 0.02% slippage per leg'], maker: [0.01, 0.01, 'Maker: 0.01% fee + 0.01% slippage per leg'], hft: [0, 0.005, 'Near-zero: no fee, 0.005% slippage per leg (HFT)'] };
const rt = (t) => 4 * (TIERS[t][0] + TIERS[t][1]);

// ───────── calculator ─────────
let tier = 'taker';
const APR = slider('apr', { fmt: (v) => `${v}%`, onInput: calc });
const DAYS = slider('days', { fmt: (v) => `${v} day${v > 1 ? 's' : ''}`, onInput: calc });
seg('tier', (v) => { tier = v; calc(); });
function calc() {
  const N = 10000, apr = APR.get() / 100, d = DAYS.get(), [fee, slip, note] = TIERS[tier];
  const gross = N * apr * d / 365, fees = 4 * N * fee / 100, slips = 4 * N * slip / 100, net = gross - fees - slips;
  const be = apr > 0 ? (fees + slips) / (N * apr / 365) : Infinity;
  const max = Math.max(gross, fees + slips, Math.abs(net), 1);
  const row = (name, v, c) => `<div><span>${name}</span><i style="width:${(Math.abs(v) / max) * 100}%;background:${c}"></i><span>${v < 0 ? '−' : '+'}${usd(Math.abs(v), 2)}</span></div>`;
  $('wf').innerHTML = row('Funding collected', gross, 'var(--up)') + row('4 × exchange fees', -fees, 'rgba(255,107,107,.6)') + row('4 × slippage', -slips, 'rgba(255,107,107,.4)') + row('Net', net, net >= 0 ? 'var(--up)' : 'var(--dn)');
  $('tier-note').textContent = `${note} = ${rt(tier).toFixed(2)}% round trip.`;
  $('wf-note').innerHTML = net >= 0
    ? `Profitable: you clear the costs after <b>${be.toFixed(1)} days</b> at this funding rate, if it holds. Real funding flips negative at times, which the backtest charges.`
    : `Loses <b>${usd(-net, 2)}</b>. At ${APR.get()}% funding you would need to hold <b>${Number.isFinite(be) ? `${be.toFixed(0)} days` : 'forever'}</b> just to pay for getting in and out${be > 60 ? ', and funding rarely stays high that long' : ''}.`;
}

// ───────── heatmap ─────────
const FUND = [1, 3, 5, 10, 25, 60, 120], COSTS = [0.02, 0.05, 0.08, 0.12, 0.2, 0.28, 0.4];
const volFor = (a) => (a <= 3 ? 0.008 : a <= 12 ? 0.008 + (a - 3) / 9 * 0.002 : a <= 25 ? 0.01 + (a - 12) / 13 * 0.002 : a <= 60 ? 0.012 + (a - 25) / 35 * 0.003 : 0.015 + (a - 60) / 60 * 0.005);
function heatmap() {
  const seeds = 6;
  let h = `<thead><tr><th></th>${COSTS.map((c) => `<th>${c.toFixed(2)}%</th>`).join('')}</tr></thead><tbody>`;
  for (const a of FUND) {
    h += `<tr><th class="rowh">${a}% / yr</th>`;
    for (const c of COSTS) {
      let ann = 0, trades = 0;
      for (let s = 0; s < seeds; s++) {
        const f = B.synthetic(a, volFor(a), 270, rng(1000 * a + s).n), want = B.makeSignal(f, c), r = B.backtest(f, want, c / 4, 0);
        trades += r.trades; ann += B.metrics(r.pnl).ann / seeds;
      }
      const tierCell = [rt('hft'), rt('maker'), rt('taker')].some((x) => Math.abs(x - c) < 1e-9);
      h += trades === 0 ? `<td class="${tierCell ? 'now' : ''}" style="background:rgba(255,255,255,.03);color:var(--ink-3)">·</td>`
        : `<td class="${tierCell ? 'now' : ''}" style="background:${heat(ann / 0.3)}">${ann >= 0 ? '+' : '−'}${Math.abs(ann * 100).toFixed(1)}%</td>`;
    }
    h += '</tr>';
  }
  $('heat').innerHTML = `${h}</tbody>`;
}

// ───────── engine replay ─────────
let regime = [60, 0.015], tier2 = 'taker', pathSeed = 1;
seg('tier2', (v) => { tier2 = v; replay(); });
$$('#regimes button').forEach((b) => b.addEventListener('click', () => { regime = b.dataset.r.split(',').map(Number); $$('#regimes button').forEach((o) => o.setAttribute('aria-pressed', String(o === b))); replay(); }));
$('reroll').addEventListener('click', () => { pathSeed++; replay(); });
function replay() {
  const [fee, slip] = TIERS[tier2], c = rt(tier2), f = B.synthetic(regime[0], regime[1], 270, rng(pathSeed * 977 + regime[0]).n);
  const want = B.makeSignal(f, c), r = B.backtest(f, want, fee, slip), m = B.metrics(r.pnl);
  const gross = []; let g = 0; f.forEach((x, i) => { if (r.held[i]) g += x; gross.push(g); });
  const xs = f.map((_, i) => i / 3);
  const fy = f.map((x) => x * B.INTERVALS_PER_YEAR * 100);
  chart($('fund-chart'), {
    title: 'Funding rate per interval, annualised', h: 220, x: { label: 'day', fmt: (v) => fmt(v) }, y: { fmt: (v) => `${fmt(v)}%` },
    series: [{ type: 'bars', x: xs, y: fy, base: 0, color: fy.map((v, i) => (r.held[i] ? (v >= 0 ? 'var(--up)' : 'var(--dn)') : 'rgba(255,255,255,.18)')), gap: 0.9 }],
    hlines: [{ y: 0, color: 'var(--line-2)', dash: false }, { y: c / 100 / 15 * B.INTERVALS_PER_YEAR * 100, color: 'var(--amber)', label: 'entry hurdle' }],
  });
  chart($('pnl-chart'), {
    title: 'Cumulative profit and loss', h: 240, x: { label: 'day', fmt: (v) => fmt(v) }, y: r.trades ? { fmt: (v) => pct(v, 2) } : { min: -0.005, max: 0.005, fmt: (v) => pct(v, 2) },
    series: [{ x: xs, y: gross, color: 'var(--up)', width: 1.6, dash: '5 4' }, { x: xs, y: m.curve, color: m.total >= 0 ? 'var(--ice)' : 'var(--dn)', width: 2.2 }],
    hlines: [{ y: 0, color: 'var(--line-2)', dash: false }],
    hover: (x) => { const i = Math.max(0, Math.min(xs.length - 1, Math.round(x * 3))); return { x: xs[i], html: `day ${xs[i].toFixed(1)} · gross <b>${pct(gross[i], 3)}</b> · net <b>${pct(m.curve[i], 3)}</b>` }; },
  });
  $('pnl-legend').innerHTML = legend([['var(--up)', 'funding collected (no costs)', true], [m.total >= 0 ? 'var(--ice)' : 'var(--dn)', 'net of all four legs']]);
  const inPct = r.held.filter(Boolean).length / f.length;
  $('eng-kpis').innerHTML = `
    <div><dt>Net over 90 days</dt><dd class="${m.total >= 0 ? 'up-t' : 'dn-t'}">${m.total >= 0 ? '+' : '−'}${pct(Math.abs(m.total), 2)}</dd><span>gross ${pct(gross[gross.length - 1], 2)}</span></div>
    <div><dt>Round trips</dt><dd>${r.trades}</dd><span>${r.trades ? `${pct(r.trades * c / 100, 2)} paid in costs` : 'signal never fired'}</span></div>
    <div><dt>Time in the trade</dt><dd>${pct(inPct, 0)}</dd><span>of 270 intervals</span></div>`;
}

try {
  calc(); replay(); heatmap();
  setStatus('Backtest engine running in your browser · ported from the Python');
} catch (e) { console.error(e); setStatus('Something went wrong starting the engine.', false); }
