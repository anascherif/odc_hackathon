import { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/router';
import Layout from '@/components/layout/Layout';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { GRID, VERDICTS, grid, isNum, num, pct, tnd, trend } from '@/lib/format';
import { Async, Empty } from '@/components/ui/States';
import { BucketChip, ScoreChip } from '@/components/ui/Chips';
import Proof from '@/components/ui/Proof';
import VerdictBar from '@/components/charts/VerdictBar';
import Timeline from '@/components/charts/Timeline';
import ActionPlan from '@/components/lists/ActionPlan';
import Glyph from '@/components/ui/Glyph';
import Ticker from '@/components/fx/Ticker';
import Pulse from '@/components/fx/Pulse';
import Briefing from '@/components/fx/Briefing';
import DeltaPill from '@/components/fx/DeltaPill';
import MiniTrend from '@/components/fx/MiniTrend';

const TILE_METRIC = { global: 'mean_score', qoe: 'qoe', qos: 'qos', behaviour: 'behaviour' };
const USAGE_ICON = { voice: 'call', data: 'swap_vert', video: 'smart_display', access: 'router' };
const LINES = [['mobile', 'Mobile'], ['maxbox', 'Maxbox']];
const NEXT_STEP = {
  network: ['Simulate a fix in the digital twin', 'science'],
  device: ['Device or box replacement offer', 'devices'],
  customer_side: ['Call back with an adapted plan', 'support_agent'],
  low_usage: ['Good experience, little-used line: reactivation or a better-suited offer', 'trending_down'],
  undetermined: ['None proposed: data missing', 'help'],
};

const PARTS = [
  ['behaviour', 'Behaviour', 0.4, 'Usage, recharges, stability'],
  ['qos', 'QoS', 0.2, 'Network score of the home site'],
  ['qoe', 'QoE', 0.4, 'What the customer lived'],
];
// the brief's grid as a 0–100 scale, read from the same GRID the chips use
const SCALE = [...GRID].reverse().map((g, i, a) => [Math.max(0, g.min), a[i + 1]?.min ?? 100, g.c]);

const Delta = ({ v, unit = 'pts' }) => (isNum(v) ? <DeltaPill v={v} unit={unit} /> : null);
const share = (part, whole) => (whole ? (100 * part) / whole : null);

/** The national score read as the brief's formula, then the four figures that say how much it costs. */
function ScoreHero({ d, period, weeks, below }) {
  const n = d.national;
  const tile = Object.fromEntries(d.tiles.map((t) => [t.key, t]));
  const g = grid(n.mean_score);
  const pos = Math.max(0, Math.min(100, n.mean_score ?? 0));
  // the weekly share below 65, and how it moved over the last four weeks (the timeline tile says the same)
  const b4 = below?.length > 4 ? below[below.length - 1] - below[below.length - 5] : null;
  const atTop = share(d.top_zones.reduce((s, z) => s + (z.priority_tnd || 0), 0), n.priority_tnd);
  const cover = share(n.measured, n.customers);
  return (
    <section className="nv-hero" aria-label="National customer score">
      <div className="nv-hero-top">
        <div className="nv-hero-score">
          <div className="lead">National customer score{period ? ` · ${period}` : ''}{weeks?.length > 1 && <span className="nv-pulse-key" title="The line behind the score: the national score, week by week">{weeks.length} weeks</span>}</div>
          <Proof metric="mean_score" block>
            <div className="nv-hero-num"><b>{isNum(n.mean_score) ? <Ticker value={Math.round(n.mean_score)} duration={1.2} /> : 'n.e.'}</b><small>/100</small></div>
          </Proof>
          {weeks?.length > 1 && <Pulse values={weeks} height={56} label={`National score week by week: ${weeks.length} weeks, from ${weeks[0]} to ${weeks[weeks.length - 1]}`} />}
          <div className="nv-hero-grade">
            <span className="lvl" style={{ '--c': g.c }}>{g.label}</span>
            <Delta v={tile.global?.trend} />
            <span className="caption">vs previous period</span>
          </div>
          <div className="nv-scale" aria-hidden="true">
            {SCALE.map(([a, b, c]) => <span key={a} style={{ width: `${b - a}%`, background: c }} />)}
            <i style={{ left: `${pos}%` }} />
          </div>
          <div className="nv-scale-labels" aria-hidden="true">{[0, 50, 65, 80, 90, 100].map((v) => <span key={v} style={{ left: `${v}%` }}>{v}</span>)}</div>
        </div>

        <div className="nv-eq">
          <div className="nv-eq-head">
            <h2>What the score is made of</h2>
            <span className="caption">Global = 0.4 × behaviour + 0.2 × QoS + 0.4 × QoE · the line marks 65</span>
          </div>
          <div className="nv-eq-terms">
            {PARTS.map(([k, label, w, note], i) => {
              const t = tile[k] || {};
              const c = grid(t.score).c;
              return [
                i > 0 && <span key={`op${k}`} className="nv-eq-op" aria-hidden="true">+</span>,
                <Proof key={k} metric={TILE_METRIC[k]} block>
                  <div className="nv-term" style={{ '--c': c }}>
                    <span className="w">{w} ×</span>
                    <span className="n">{label}</span>
                    <div className="v"><b>{isNum(t.score) ? <Ticker value={Math.round(t.score)} /> : 'n.e.'}</b><Delta v={t.trend} /></div>
                    <div className="bar"><span style={{ width: `${Math.max(0, Math.min(100, t.score ?? 0))}%` }} /><i /></div>
                    <div className="facts"><strong>{pct(t.share_below_65)}</strong> of customers below 65<br />{k === 'qoe' ? <>Measured for <strong>{pct(n.coverage, 0)}</strong> of customers</> : note}</div>
                  </div>
                </Proof>,
              ];
            })}
          </div>
        </div>
      </div>

      <div className="nv-ledger">
        <div>
          <div className="k">Customers below 65<Link href="/customers">Target list<span className="icon">chevron_right</span></Link></div>
          <div className="row-v">
            <div className="v"><Proof metric="below_65"><Ticker value={n.below_65} /></Proof></div>
            <MiniTrend values={below} up="bad" label={below ? `Share below 65, week by week: from ${below[0]} % to ${below[below.length - 1]} %` : undefined} />
          </div>
          <div className="s">{isNum(b4) && <DeltaPill v={b4} unit="pts" up="bad" title="Share below 65, against four weeks earlier" />}{pct(n.share_below_65)} of {num(n.measured)} measured</div>
        </div>
        <div>
          <div className="k">Value at risk<Link href="/priorities">Fix first<span className="icon">chevron_right</span></Link></div>
          <div className="v hot"><Proof metric="value_at_risk"><Ticker value={n.priority_tnd} /></Proof><small>TND</small></div>
          {isNum(atTop) && <div className="nv-meter" title={`${pct(atTop, 0)} of the value at risk sits in the ${d.top_zones.length} governorates listed below`}><span style={{ width: `${Math.min(100, atTop)}%` }} /></div>}
          <div className="s">{isNum(atTop) ? <><b>{pct(atTop, 0)}</b> in the {d.top_zones.length} governorates below</> : 'Value × churn × (1 + gravity)'}</div>
        </div>
        <div>
          <div className="k">Expected churners</div>
          <div className="v"><Proof metric="churn_expected"><Ticker value={n.churn_expected} /></Proof></div>
          <div className="s" title="The sum of every customer's churn probability">{isNum(n.churn_rate) ? <><b>{pct(n.churn_rate)}</b> of {num(n.customers)} customers</> : 'Sum of churn probabilities'}</div>
        </div>
        <div>
          <div className="k">Not evaluated<Link href="/trust">Data quality<span className="icon">chevron_right</span></Link></div>
          <div className="v" style={{ color: 'var(--text-2)' }}><Proof metric="not_evaluated"><Ticker value={n.customers - n.measured} /></Proof></div>
          {isNum(cover) && <div className="nv-meter ink" title={`${pct(cover, 0)} of customers have a QoE measure`}><span style={{ width: `${Math.min(100, cover)}%` }} /></div>}
          <div className="s">{isNum(cover) ? <><b>{pct(cover, 0)}</b> measured · no QoE yet, never averaged in</> : 'No QoE yet, never averaged in'}</div>
        </div>
      </div>
    </section>
  );
}

/** Facts worth saying out loud, computed from the dashboard figures; each one says where to act. */
function briefing(d, router, openVerdict) {
  const n = d.national; const out = [];
  const worst = d.top_zones[0];
  if (worst && isNum(worst.share_below_65) && n.share_below_65) {
    out.push({ figure: Math.round(worst.share_below_65), unit: '%', cta: `Open ${worst.name} on the map`, onOpen: () => router.push(`/zones?g=${worst.id}`),
      text: <>of measured customers in <b>{worst.name}</b> are below 65: <b>{(worst.share_below_65 / n.share_below_65).toFixed(1)}×</b> the national rate.</> });
  }
  const v = d.verdicts.filter((x) => x.verdict !== 'undetermined' && x.n > 0).sort((a, b) => b.n - a.n)[0];
  if (v) {
    out.push({ figure: Math.round(v.share), unit: '%', cta: NEXT_STEP[v.verdict][0], onOpen: () => openVerdict(v.verdict),
      text: <>of the impacted customers point to the <b>{VERDICTS[v.verdict].label.toLowerCase()}</b>. {VERDICTS[v.verdict].owner} owns <b>{num(v.n)}</b> cases.</> });
  }
  const fall = d.top_zones.filter((z) => isNum(z.trend) && z.trend < 0).sort((a, b) => a.trend - b.trend)[0];
  if (fall) {
    out.push({ figure: fall.trend.toFixed(1), unit: 'pts', cta: `Open ${fall.name}`, onOpen: () => router.push(`/zones?g=${fall.id}`),
      text: <><b>{fall.name}</b> lost the most ground against the previous period. National: {trend(n.trend)} pts.</> });
  }
  const u = d.usages.filter((x) => isNum(x.score)).sort((a, b) => a.score - b.score)[0];
  if (u) {
    out.push({ figure: Math.round(u.score), unit: '/100', cta: 'See who is affected', onOpen: () => router.push('/customers'),
      text: <><b>{u.label}</b> is the weakest usage: {pct(u.share_below_65, 0)} of the customers who use it are below 65.</> });
  }
  const top = d.top_zones.reduce((s, z) => s + (z.priority_tnd || 0), 0);
  if (n.priority_tnd) {
    out.push({ figure: num(n.priority_tnd), unit: 'TND', cta: 'Rank the fixes', onOpen: () => router.push('/priorities'),
      text: <>at risk over 12 months. <b>{pct((100 * top) / n.priority_tnd, 0)}</b> of it sits in the {d.top_zones.length} governorates below.</> });
  }
  return out;
}

const PERIOD = (p) => new Date(`${p}-01`).toLocaleDateString('en-GB', { month: 'long' });

/** Predictive CX KPIs (M9): next month with its range, beside the last check against what happened. */
function Predictive({ d }) {
  return (
    <div className="nv-box mb-3">
      <h2><span className="icon">online_prediction</span>Next month, predicted<span className="caption ms-auto">{d.scope === 'governorate' ? 'Selected governorate' : 'National'} · weighted by customers · M9</span></h2>
      <div className="nv-pred">
        {d.kpis.map((k) => (
          <div key={k.kpi} className="nv-pred-tile">
            <span className="l">{k.label}</span>
            {k.forecast && (
              <span className="v">{k.forecast.value}<small>{k.unit}</small><span className="caption ms-2">in {PERIOD(k.forecast.period)}</span></span>
            )}
            {k.forecast?.low != null && (
              <span className="nv-pred-range" title={`Range ${k.forecast.low} – ${k.forecast.high} ${k.unit}`}>
                {k.forecast.low} – {k.forecast.high} {k.unit}
              </span>
            )}
            {k.backtest && (
              <span className="nv-pred-check">
                Last check, {PERIOD(k.backtest.period)}: predicted <b>{k.backtest.predicted}</b>, observed <b>{k.backtest.observed}</b>
                {k.backtest.inside_range_pct != null && <> · {k.backtest.inside_range_pct} % of zones inside the range</>}
              </span>
            )}
          </div>
        ))}
      </div>
      <div className="caption mt-2">{d.note} A prediction, not a promise: the check shows how far it was last time.</div>
    </div>
  );
}

/** Product line × usage: QoE per cell; "n.e." where the usage is not observed for that line. */
function UsageMatrix({ usages, matrix }) {
  const row = (p) => matrix.find((m) => m.product === p) || {};
  return (
    <table className="nv-table nv-matrix">
      <thead>
        <tr>
          <th />
          {usages.map((u) => <th key={u.key} className="num"><span className="icon" style={{ fontSize: 15, verticalAlign: -3, marginRight: 4 }}>{USAGE_ICON[u.key]}</span>{u.label}</th>)}
        </tr>
      </thead>
      <tbody>
        {LINES.map(([p, label]) => (
          <tr key={p}>
            <td><strong>{label}</strong></td>
            {usages.map((u) => {
              const v = row(p)[u.key];
              const n = row(p)[`n_${u.key}`];
              return (
                <td key={u.key} className="num">
                  {isNum(v) && n > 0
                    ? <span className="nv-mcell" style={{ '--c': grid(v).c }}><b>{Math.round(v)}</b><small>{num(n)}</small></span>
                    : <span className="nv-mcell ne" title="This usage is not observed for this product line">n.e.</span>}
                </td>
              );
            })}
          </tr>
        ))}
        <tr className="nv-matrix-total">
          <td><strong>All</strong><div className="caption">below 65 · coverage</div></td>
          {usages.map((u) => (
            <td key={u.key} className="num">
              <ScoreChip value={u.score} />
              <div className="caption mt-1">{pct(u.share_below_65, 0)} · {pct(u.coverage, 0)}</div>
            </td>
          ))}
        </tr>
      </tbody>
    </table>
  );
}

export default function Executive() {
  const router = useRouter();
  const { filters, setFilter, reset, meta } = useFilters();
  // the weekly series is national (product only): drawn beside the score only when the score is national too
  const national = Object.entries(filters).every(([k, v]) => k === 'product' || !v);
  const q = useApi('/dashboard', filters);
  const openVerdict = (v) => {
    if (v === 'network') { router.push('/priorities'); return; }
    if (v === 'low_usage') { router.push('/zones'); return; }
    setFilter('verdict', v); router.push('/customers');
  };
  const tl = useApi('/timeline', { product: filters.product });
  const [hotVerdict, setHotVerdict] = useState(null);
  const pred = useApi('/predictive', { product: filters.product, gov: filters.gov });

  return (
    <Layout title="Executive overview">
      <Async q={q} lines={16}>
        {(d) => (d.national.customers === 0 ? (
          <Empty title="No customer matches these filters" icons={['filter_alt', 'filter_alt_off', 'groups']}
            action={<button type="button" className="nv-act primary" onClick={reset}><span className="icon">restart_alt</span>Clear the filters</button>}>
            The combination leaves nobody to score. Remove a filter from the bar above, or start again.
          </Empty>
        ) : (
          <>
            <ScoreHero d={d} period={meta?.period} weeks={national ? tl.data?.rows?.map((r) => r.mean_score) : null} below={national ? tl.data?.rows?.map((r) => r.share_below_65) : null} />
            <Briefing key={JSON.stringify(filters)} items={briefing(d, router, openVerdict)} />

            <div className="nv-box">
              <h2><span className="icon">timeline</span>The year, week by week<span className="caption ms-auto">{tl.data?.scope === 'Network, all sites' ? 'Network, all sites' : `National · ${filters.product ? (filters.product === 'maxbox' ? 'Maxbox' : 'Mobile') : 'all product lines'} · measured customers`}</span></h2>
              <Async q={tl} lines={6}>
                {(t) => (t.rows.length ? <Timeline key={filters.product || 'all'} rows={t.rows} labels={t.labels} forecast={t.forecast} effects={t.events} /> : <Empty icon="timeline">The weekly series appears when timeline_national is built.</Empty>)}
              </Async>
              {tl.data?.note && <div className="caption mt-2">{tl.data.note}</div>}
              {tl.data?.forecast_note && <div className="caption mt-2"><span className="icon" style={{ fontSize: 14, verticalAlign: -2 }}>schedule</span> {tl.data.forecast_note}</div>}
            </div>

            {pred.data?.kpis?.length > 0 && <Predictive d={pred.data} />}

            <div className="row g-3">
              <div className="col-7">
                <div className="nv-box">
                  <h2><span className="icon">location_on</span>Governorates to look at first<Link href="/zones" className="ms-auto" style={{ fontSize: 13 }}>Open the map →</Link></h2>
                  <table className="nv-table">
                    <thead><tr><th>Governorate</th><th className="num">Below 65</th><th className="num">Impacted</th><th className="num">Score</th>{d.top_zones.some((z) => z.trend != null) && <th className="num">Trend</th>}<th className="num">Value at risk</th></tr></thead>
                    <tbody>
                      {d.top_zones.map((z) => (
                        <tr key={z.id} className="click" onClick={() => router.push(`/zones?g=${z.id}`)}>
                          <td><strong>{z.name}</strong></td>
                          <td className="num"><BucketChip bucket={z.bucket} share={z.share_below_65} /></td>
                          <td className="num">{num(z.below_65)}</td>
                          <td className="num"><ScoreChip value={z.mean_score} /></td>
                          {d.top_zones.some((x) => x.trend != null) && <td className="num">{isNum(z.trend) ? <DeltaPill v={z.trend} unit="" /> : '—'}</td>}
                          <td className="num">{tnd(z.priority_tnd)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="nv-box">
                  <h2><span className="icon">grid_view</span>QoE by usage and product line</h2>
                  <UsageMatrix usages={d.usages} matrix={d.matrix} />
                  <div className="caption mt-2">Mean QoE of the measured customers; the small figure is how many were observed. Grey “n.e.”: not observed, never averaged.</div>
                </div>
              </div>
              <div className="col-5">
                <div className="nv-box">
                  <h2><span className="icon">alt_route</span>Who owns the problem?</h2>
                  <VerdictBar rows={d.verdicts} hot={hotVerdict} onHover={setHotVerdict} onPick={openVerdict} />
                  <div className="nv-owners" onMouseLeave={() => setHotVerdict(null)}>
                    {d.verdicts.filter((r) => r.n > 0).map((r) => (
                      <button key={r.verdict} type="button" className={`nv-owner${hotVerdict === r.verdict ? ' hot' : ''}`} style={{ '--c': VERDICTS[r.verdict].c }}
                        onMouseEnter={() => setHotVerdict(r.verdict)} onFocus={() => setHotVerdict(r.verdict)}
                        disabled={r.verdict === 'undetermined'} onClick={() => openVerdict(r.verdict)}>
                        <span className="nv-owner-ic"><Glyph name={r.verdict} size={19} /><i /></span>
                        <span className="who"><b>{VERDICTS[r.verdict].owner === '—' ? 'Nobody yet' : VERDICTS[r.verdict].owner}</b><small>{NEXT_STEP[r.verdict][0]}</small></span>
                        <strong><Ticker value={r.n} /></strong>
                        {r.verdict !== 'undetermined' && <span className="icon go">chevron_right</span>}
                      </button>
                    ))}
                  </div>
                </div>
                <div className="nv-box">
                  <h2><span className="icon">task_alt</span>Action plan<Link href="/priorities" className="ms-auto" style={{ fontSize: 13 }}>All actions →</Link></h2>
                  <ActionPlan compact />
                </div>
              </div>
            </div>
          </>
        ))}
      </Async>
    </Layout>
  );
}
