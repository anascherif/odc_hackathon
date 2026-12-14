import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/router';
import Layout from '@/components/layout/Layout';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { BUCKETS, VERDICTS, grid, isNum, num, pct, tnd, trend } from '@/lib/format';
import { Async, Empty } from '@/components/ui/States';
import { OverviewSkeleton, SkChart } from '@/components/ui/Skeleton';
import { ScoreChip } from '@/components/ui/Chips';
import Proof from '@/components/ui/Proof';
import YearChart from '@/components/charts/YearChart';
import ActionPlan from '@/components/lists/ActionPlan';
import Ticker from '@/components/fx/Ticker';
import Briefing from '@/components/fx/Briefing';

const USAGE_ICON = { voice: 'call', data: 'swap_vert', video: 'smart_display', access: 'router' };
const LINES = [['mobile', 'Mobile'], ['maxbox', 'Maxbox']];
const NEXT_STEP = {
  network: ['Simulate a fix in the digital twin', 'science'],
  device: ['Device or box replacement offer', 'devices'],
  customer_side: ['Call back with an adapted plan', 'support_agent'],
  low_usage: ['Good experience, little-used line: reactivation or a better-suited offer', 'trending_down'],
  undetermined: ['None proposed: data missing', 'help'],
};
// gradient orbs (DiceBear Glass, CC0): one per figure and per owner, in the hue of what it stands for
// each orb's own hue: a picked card, its ring and its main legend dot take it, so the ring matches the icon
const ORB_HEX = { mint: '#47ebb4', red: '#eb4762', amber: '#ebb447', violet: '#6247eb', pink: '#eb4799', lime: '#b4eb47', sky: '#5ec8f2' };
const OWNER_ORB = { network: 'sky', device: 'pink', customer_side: 'amber-2', low_usage: 'lime', undetermined: 'violet' };
const share = (part, whole) => (whole ? (100 * part) / whole : null);
const SPANS = [['year', 'Whole year', 0], ['6m', 'Last 6 months', 26], ['3m', 'Last 3 months', 13]];

/** castvalue's period picker: a small menu under a button. */
function SpanPicker({ value, onChange }) {
  const cur = SPANS.find((s) => s[0] === value) || SPANS[0];
  return (
    <details className="cvx-pick">
      <summary><span className="icon" style={{ fontSize: 17 }}>calendar_month</span>{cur[1]}<span className="icon" style={{ fontSize: 18 }}>expand_more</span></summary>
      <div>
        {SPANS.map(([k, label]) => (
          <button key={k} type="button" className={k === value ? 'on' : ''} onClick={(e) => { onChange(k); e.currentTarget.closest('details')?.removeAttribute('open'); }}>
            {label}<span>{k === value ? '✓' : ''}</span>
          </button>
        ))}
      </div>
    </details>
  );
}

function Orb({ name, size = 30, grey = false }) {
  return <img className={`cvx-orb${grey ? ' grey' : ''}`} src={`/img/orbs/${name}.svg`} alt="" width={size} height={size} style={{ width: size, height: size }} />;
}

function useWidth() {
  const ref = useRef(null);
  const [w, setW] = useState(0);
  useEffect(() => {
    if (!ref.current) return undefined;
    const ro = new ResizeObserver(([e]) => setW(Math.round(e.contentRect.width)));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

/** The five headline figures. Each card also says what the ring card shows when it is picked. */
function figures(d) {
  const n = d.national;
  const tile = Object.fromEntries(d.tiles.map((t) => [t.key, t]));
  const g = grid(n.mean_score);
  const top = d.top_zones.reduce((s, z) => s + (z.priority_tnd || 0), 0);
  const atTop = share(top, n.priority_tnd);
  const notEval = n.customers - n.measured;
  return [
    {
      key: 'score', orb: 'mint', label: 'Customer score', c: ORB_HEX.mint, tc: g.c, value: n.mean_score, unit: '/100', tag: g.label,
      sub: <><b>{pct(n.coverage, 0)}</b> of customers measured</>, proof: 'mean_score',
      ring: { v: n.mean_score, big: Math.round(n.mean_score), small: '/100', label: g.label },
      legend: [
        ['Measured customers', num(n.measured), ORB_HEX.mint],
        ['QoE coverage', pct(n.coverage, 0), '#5ec8f2'],
        ['Below 65', pct(n.share_below_65), '#ef5350'],
      ],
      cta: ['See how a score is made', '/trust'],
    },
    {
      key: 'below', orb: 'red', label: 'Customers below 65', c: ORB_HEX.red, value: n.below_65, unit: '', tag: pct(n.share_below_65),
      sub: <>of <b>{num(n.measured)}</b> measured customers</>, proof: 'below_65',
      ring: { v: n.share_below_65, big: n.share_below_65?.toFixed(1), small: '%', label: 'of measured' },
      legend: [
        ['Below 65', num(n.below_65), ORB_HEX.red],
        ['65 and above', num(n.measured - n.below_65), '#4caf50'],
        ['Not measured yet', num(notEval), '#8a8a8a'],
      ],
      cta: ['Open the target list', '/customers'],
    },
    {
      key: 'value', orb: 'amber', label: 'Value at risk', c: ORB_HEX.amber, value: n.priority_tnd, unit: 'TND', tag: null,
      sub: isNum(atTop) ? <>over 12 months · <b>{pct(atTop, 0)}</b> in {d.top_zones.length} governorates</> : 'Value × churn × (1 + gravity), over 12 months', proof: 'value_at_risk',
      ring: { v: atTop, big: isNum(atTop) ? atTop.toFixed(1) : 'n.e.', small: '%', label: `in ${d.top_zones.length} governorates` },
      legend: [
        ['Total at risk', tnd(n.priority_tnd), ORB_HEX.amber],
        [`In the ${d.top_zones.length} governorates`, tnd(top), '#ffb74d'],
        ['Everywhere else', tnd(n.priority_tnd - top), '#8a8a8a'],
      ],
      cta: ['Rank the fixes', '/priorities'],
    },
    {
      key: 'churn', orb: 'violet', label: 'Expected churners', c: ORB_HEX.violet, value: n.churn_expected, unit: '', tag: pct(n.churn_rate),
      sub: <>of <b>{num(n.customers)}</b> customers</>, proof: 'churn_expected',
      ring: { v: n.churn_rate, big: n.churn_rate?.toFixed(1), small: '%', label: 'of customers' },
      legend: [
        ['Expected churners', num(Math.round(n.churn_expected)), ORB_HEX.violet],
        ['Contacts per 1,000', num(n.complaints_per_1000), '#b39dff'],
        ['Silent per 1,000', num(n.silent_per_1000), '#8a8a8a'],
      ],
      cta: ['See who may leave', '/customers'],
    },
  ];
}

const PARTS = [
  ['behaviour', 'Behaviour', 'pink', 0.4, 'mean_behaviour'],
  ['qos', 'QoS', 'lime', 0.2, 'mean_qos'],
  ['qoe', 'QoE', 'sky', 0.4, 'mean_qoe'],
];

/** The three parts of the score (0.4 Behaviour + 0.2 QoS + 0.4 QoE), shaped like the headline figures. */
function parts(d) {
  const n = d.national;
  const tile = Object.fromEntries(d.tiles.map((t) => [t.key, t]));
  return PARTS.map(([key, label, orb, w, proof]) => {
    const t = tile[key] || {};
    const g = grid(t.score);
    const below = t.share_below_65;
    return {
      key, orb, label, c: ORB_HEX[orb], tc: g.c, value: t.score, unit: '/100', tag: g.label, proof,
      sub: <><b>{pct(below)}</b> below 65 · <b>{Math.round(w * 100)} %</b> of the score</>,
      ring: { v: t.score, big: isNum(t.score) ? Math.round(t.score) : 'n.e.', small: '/100', label: g.label },
      legend: [
        ['Weight in the score', `${w} ×`, ORB_HEX[orb]],
        ['Below 65', pct(below), '#ef5350'],
        key === 'qoe' ? ['Customers measured', pct(n.coverage, 0), '#5ec8f2'] : ['65 and above', isNum(below) ? pct(100 - below) : 'n.e.', '#4caf50'],
      ],
      cta: ['See how a score is made', '/trust'],
    };
  });
}

/** One headline card. Picking it shows it in the ring card. */
function Kpi({ x, k, on, onPick }) {
  return (
    <div role="button" tabIndex={0} aria-pressed={on} className={`cvx-kpi${on ? ' on' : ''}`} style={{ '--k': k, '--kc': x.c, '--tc': x.tc || x.c }}
      onClick={() => onPick(x.key)} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onPick(x.key); } }}>
      <span className="cvx-who"><Orb name={x.orb} size={30} />{x.label}</span>
      <div className="val"><strong>{isNum(x.value) ? <Ticker value={Math.round(x.value)} /> : 'n.e.'}</strong>{x.unit && <small>{x.unit}</small>}{x.tag && <span className="tag">{x.tag}</span>}</div>
      <p>{x.sub}</p>
    </div>
  );
}

function Ring({ f }) {
  const v = Math.max(0, Math.min(100, f.ring.v ?? 0));
  return (
    <div className="cvx-ring" key={f.key}>
      <svg viewBox="0 0 120 120" role="img" aria-label={`${f.ring.big}${f.ring.small} ${f.ring.label}`}>
        <circle className="trk" cx="60" cy="60" r="46" />
        <circle className="val" cx="60" cy="60" r="46" pathLength="100" strokeDasharray={`${v} ${100 - v}`} style={{ stroke: f.c }} />
      </svg>
      <div>
        <Proof metric={f.proof}><strong>{f.ring.big}<small>{f.ring.small}</small></strong></Proof>
        <span className="l">{f.ring.label}</span>
      </div>
    </div>
  );
}

/** Who owns the problem, as castvalue's "Days won": an orb and a pill bar per owner, true to scale. */
function Owners({ rows, onPick }) {
  const list = rows.filter((r) => r.n > 0).sort((a, b) => b.n - a.n);
  const max = Math.max(...list.map((r) => r.n), 1);
  return (
    <div className="cvx-owners">
      {list.map((r, k) => {
        const v = VERDICTS[r.verdict];
        const owner = v.owner === '—' ? 'nobody yet' : v.owner;
        return (
          <button key={r.verdict} type="button" className="cvx-own" style={{ '--c': v.c, '--k': k }} disabled={r.verdict === 'undetermined'}
            onClick={() => onPick(r.verdict)} title={`${v.label}: ${num(r.n)} customers · next step: ${NEXT_STEP[r.verdict][0]}`}>
            <Orb name={OWNER_ORB[r.verdict]} size={42} grey={r.verdict === 'undetermined'} />
            <div style={{ flex: 1 }}>
              <div className="bar">
                <i style={{ width: `${Math.max(2, (100 * r.n) / max)}%` }} />
                <span><strong>{num(r.n)}</strong>{v.label}<em>· {owner}</em></span>
                <b>{pct(r.share, r.share < 1 ? 1 : 0)}</b>
              </div>
            </div>
          </button>
        );
      })}
    </div>
  );
}

/** The governorates to look at first, as castvalue's bar chart: share below 65, with the national rate dashed. */
function GovBars({ zones, national, onPick }) {
  const [ref, W] = useWidth();
  const [hot, setHot] = useState(null);
  const H = 290; const L = 40; const R = 92; const T = 26; const B = 48;
  const vals = zones.map((z) => z.share_below_65 || 0);
  const step = Math.max(...vals, national || 0) > 20 ? 10 : 5;
  const top = Math.ceil((Math.max(...vals, national || 0) * 1.12) / step) * step || step;
  const y = (v) => T + (H - T - B) * (1 - v / top);
  const bw = W > 0 ? (W - L - R) / zones.length : 0;
  const ticks = Array.from({ length: top / step + 1 }, (_, i) => i * step);
  const lines = (name) => {
    if (name.length <= 11 || !name.includes(' ')) return [name];
    const cut = name.lastIndexOf(' ', Math.ceil(name.length / 2) + 2);
    return cut > 0 ? [name.slice(0, cut), name.slice(cut + 1)] : [name];
  };
  const z = hot != null ? zones[hot] : null;
  return (
    <div className={`cvx-bars${hot != null ? ' hovering' : ''}`} ref={ref}>
      {W > 0 && (
        <svg width={W} height={H} role="img" aria-label={`Share of measured customers below 65 in ${zones.length} governorates, national rate ${national} %`}>
          {ticks.map((t) => (
            <g key={t}>
              <line className="grid" x1={L} x2={W - R + 4} y1={y(t)} y2={y(t)} />
              <text className="ytick" x={L - 8} y={y(t) + 4} textAnchor="end">{t} %</text>
            </g>
          ))}
          {zones.map((zn, i) => {
            const v = zn.share_below_65 || 0;
            const x = L + i * bw + bw * 0.2;
            const w = bw * 0.6;
            return (
              <g key={zn.id} onMouseEnter={() => setHot(i)} onMouseLeave={() => setHot(null)} onClick={() => onPick(zn.id)}>
                <rect x={L + i * bw} y={T} width={bw} height={H - T - B} fill="transparent" style={{ cursor: 'pointer' }} />
                <rect className={`bar${hot === i ? ' hot' : ''}`} x={x} y={y(v)} width={w} height={Math.max(0, y(0) - y(v))} rx="5" fill={BUCKETS[zn.bucket]?.c || '#8a8a8a'} style={{ animationDelay: `${200 + i * 60}ms` }} />
                <text className="vlab" x={x + w / 2} y={y(v) - 7} textAnchor="middle">{v.toFixed(1)}</text>
                {lines(zn.name).map((t, j) => <text key={j} className="xlab" x={x + w / 2} y={H - B + 19 + j * 15} textAnchor="middle">{t}</text>)}
              </g>
            );
          })}
          {isNum(national) && (
            <g>
              <line className="ref" x1={L} x2={W - R} y1={y(national)} y2={y(national)} />
              <text className="reflab" x={W - R + 8} y={y(national) - 3} textAnchor="start">National</text>
              <text className="reflab" x={W - R + 8} y={y(national) + 13} textAnchor="start">{national} %</text>
            </g>
          )}
        </svg>
      )}
      {z && (
        <div className="cvx-tip" style={{ left: 14 + L + hot * bw + bw / 2, top: y(z.share_below_65 || 0) - 4 }}>
          <strong>{z.name}</strong>
          <span>Below 65<b>{pct(z.share_below_65)} · {num(z.below_65)}</b></span>
          <span>Score<b>{isNum(z.mean_score) ? Math.round(z.mean_score) : 'n.e.'}/100</b></span>
          <span>Value at risk<b>{tnd(z.priority_tnd)}</b></span>
          {isNum(z.trend) && <span>Trend<b>{trend(z.trend)} pts</b></span>}
        </div>
      )}
    </div>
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
    <article className="cvx-card" style={{ '--k': 1 }}>
      <div className="cvx-card-head">
        <h2><Orb name="purple" size={26} />Next month, predicted</h2>
        <span className="sub">{d.scope === 'governorate' ? 'Selected governorate' : 'National'} · weighted by customers</span>
      </div>
      <div className="cvx-card-body">
        <div className="cvx-pred">
          {d.kpis.map((k) => (
            <div key={k.kpi}>
              <span className="l">{k.label}</span>
              {k.forecast && <span className="v">{k.forecast.value}<small>{k.unit} in {PERIOD(k.forecast.period)}</small></span>}
              {k.forecast?.low != null && <span className="r">Range {k.forecast.low} – {k.forecast.high} {k.unit}</span>}
              {k.backtest && (
                <span className="c">
                  Last check, {PERIOD(k.backtest.period)}: predicted <b>{k.backtest.predicted}</b>, observed <b>{k.backtest.observed}</b>
                  {k.backtest.inside_range_pct != null && <> · {k.backtest.inside_range_pct} % of zones inside the range</>}
                </span>
              )}
            </div>
          ))}
        </div>
      </div>
    </article>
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
  const q = useApi('/dashboard', filters);
  const tl = useApi('/timeline', { product: filters.product });
  const pred = useApi('/predictive', { product: filters.product, gov: filters.gov });
  // no card picked = the general overview (the customer score); picking the picked card again goes back to it
  const [pick, setPick] = useState(null);
  const toggle = (key) => setPick((p) => (p === key ? null : key));
  const [span, setSpan] = useState('year');
  const openVerdict = (v) => {
    // the overview is already narrowed to this owner: picking it again brings back every owner
    if (filters.verdict === v) { setFilter('verdict', ''); return; }
    if (v === 'network') { router.push('/priorities'); return; }
    if (v === 'low_usage') { router.push('/zones'); return; }
    router.push(`/customers?verdict=${v}`);
  };

  return (
    <Layout title="Executive overview">
      <Async q={q} skeleton={<OverviewSkeleton />}>
        {(d) => {
          if (d.national.customers === 0) {
            return (
              <Empty title="No customer matches these filters" icons={['filter_alt', 'filter_alt_off', 'groups']}
                action={<button type="button" className="nv-act primary" onClick={reset}><span className="icon">restart_alt</span>Clear the filters</button>}>
                The combination leaves nobody to score. Remove a filter from the bar above, or start again.
              </Empty>
            );
          }
          const n = d.national;
          const figs = figures(d);
          const scoreParts = parts(d);
          const f = [...figs, ...scoreParts].find((x) => x.key === pick) || figs[0];
          return (
            <div className="cvx">
              <div className="cvx-head"><h1>Executive overview</h1></div>

              <section className="cvx-kpis" aria-label="Headline figures: pick one to read it in the ring">
                {figs.map((x, k) => <Kpi key={x.key} x={x} k={k} on={pick === x.key} onPick={toggle} />)}
              </section>

              <section className="cvx-kpis three" aria-label="The three parts of the score: pick one to read it in the ring">
                {scoreParts.map((x, k) => <Kpi key={x.key} x={x} k={k + 4} on={pick === x.key} onPick={toggle} />)}
              </section>

              <section className="cvx-grid">
                <article className="cvx-card cvx-chart" style={{ '--k': 1 }}>
                  <div className="cvx-card-head">
                    <h2><Orb name="emerald" size={26} />The year, week by week</h2>
                    <div className="cvx-head-tools">
                      <span className="cvx-key"><i style={{ background: '#ff7900' }} />{tl.data?.labels?.score || 'Score'}</span>
                      <span className="cvx-key dash"><i style={{ borderColor: '#7c5cff' }} />Next 4 weeks</span>
                      <SpanPicker value={span} onChange={setSpan} />
                    </div>
                  </div>
                  <div className="cvx-card-body">
                    <Async q={tl} skeleton={<SkChart height={360} />}>
                      {(t) => {
                        const weeks = SPANS.find((s) => s[0] === span)?.[2] || 0;
                        const rows = weeks ? t.rows.slice(-weeks) : t.rows;
                        return rows.length
                          ? <YearChart key={`${filters.product || 'all'}-${span}`} rows={rows} forecast={t.forecast} labels={t.labels} height={360} />
                          : <Empty icon="timeline">The weekly series appears when timeline_national is built.</Empty>;
                      }}
                    </Async>
                  </div>
                </article>

                <article className="cvx-card cvx-ringcard" style={{ '--k': 2, '--kc': f.c }}>
                  <div className="cvx-card-head"><h2><Orb name={f.orb} size={26} />{f.label}</h2></div>
                  <div className="cvx-ringbody">
                    <Ring f={f} />
                    <div className="cvx-legend">
                      {f.legend.map(([l, v, c]) => <div key={l}><span><i style={{ background: c }} />{l}</span><strong>{v}</strong></div>)}
                    </div>
                    <Link className="cvx-cta" href={f.cta[1]}>{f.cta[0]} →</Link>
                  </div>
                </article>
              </section>

              <section className="cvx-grid2">
                <article className="cvx-card" style={{ '--k': 3 }}>
                  <div className="cvx-card-head">
                    <h2>Who owns the problem?</h2>
                    <span className="sub">{num(d.verdicts.reduce((s, r) => s + r.n, 0))} impacted customers</span>
                  </div>
                  <Owners rows={d.verdicts} onPick={openVerdict} />
                </article>
                <article className="cvx-card" style={{ '--k': 4 }}>
                  <div className="cvx-card-head">
                    <h2>Governorates to look at first<span className="cvx-h2-sub">share below 65</span></h2>
                    <Link href="/zones" className="more">Open the map →</Link>
                  </div>
                  <GovBars zones={d.top_zones} national={n.share_below_65} onPick={(id) => router.push(`/zones?g=${id}`)} />
                </article>
              </section>

              <Briefing key={JSON.stringify(filters)} items={briefing(d, router, openVerdict)} />

              {pred.data?.kpis?.length > 0 && <Predictive d={pred.data} />}

              <section className="cvx-grid2 even">
                <article className="cvx-card" style={{ '--k': 1 }}>
                  <div className="cvx-card-head"><h2>QoE by usage and product line</h2></div>
                  <div className="cvx-card-body">
                    <UsageMatrix usages={d.usages} matrix={d.matrix} />
                  </div>
                </article>
                <article className="cvx-card" style={{ '--k': 2 }}>
                  <div className="cvx-card-head"><h2>Action plan</h2><Link href="/priorities" className="more">All actions →</Link></div>
                  <div className="cvx-card-body"><ActionPlan compact /></div>
                </article>
              </section>
            </div>
          );
        }}
      </Async>
    </Layout>
  );
}
