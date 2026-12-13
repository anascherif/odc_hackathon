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

const TILE_METRIC = { global: 'mean_score', qoe: 'qoe', qos: 'qos', behaviour: 'behaviour' };
const USAGE_ICON = { voice: 'call', data: 'swap_vert', video: 'smart_display', access: 'router' };
const LINES = [['mobile', 'Mobile'], ['maxbox', 'Maxbox']];
const NEXT_STEP = {
  network: ['Simulate a fix in the digital twin', 'science'],
  device: ['Device or box replacement offer', 'devices'],
  customer_side: ['Call back with an adapted plan', 'support_agent'],
  undetermined: ['None proposed: data missing', 'help'],
};

const PARTS = [
  ['behaviour', 'Behaviour', 0.4, 'Usage, recharges, stability'],
  ['qos', 'QoS', 0.2, 'Network score of the home site'],
  ['qoe', 'QoE', 0.4, 'What the customer lived'],
];
// the brief's grid as a 0–100 scale, read from the same GRID the chips use
const SCALE = [...GRID].reverse().map((g, i, a) => [Math.max(0, g.min), a[i + 1]?.min ?? 100, g.c]);

function Delta({ v, unit = 'pts' }) {
  if (!isNum(v)) return null;
  return <span className={`nv-delta ${v < 0 ? 'down' : 'up'}`} title="Against the previous period">{v > 0 ? '▲ +' : '▼ '}{Math.abs(v).toFixed(1)} {unit}</span>;
}

/** The national score read as the brief's formula, then the four figures that say how much it costs. */
function ScoreHero({ d, period }) {
  const n = d.national;
  const tile = Object.fromEntries(d.tiles.map((t) => [t.key, t]));
  const g = grid(n.mean_score);
  const pos = Math.max(0, Math.min(100, n.mean_score ?? 0));
  return (
    <section className="nv-hero" aria-label="National customer score">
      <div className="nv-hero-top">
        <div className="nv-hero-score">
          <div className="lead">National customer score{period ? ` · ${period}` : ''}</div>
          <Proof metric="mean_score" block>
            <div className="nv-hero-num"><b>{isNum(n.mean_score) ? Math.round(n.mean_score) : 'n.e.'}</b><small>/100</small></div>
          </Proof>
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
                    <div className="v"><b>{isNum(t.score) ? Math.round(t.score) : 'n.e.'}</b><Delta v={t.trend} /></div>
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
          <div className="v"><Proof metric="below_65">{num(n.below_65)}</Proof></div>
          <div className="s">{pct(n.share_below_65)} of {num(n.measured)} measured</div>
        </div>
        <div>
          <div className="k">Value at risk<Link href="/priorities">Fix first<span className="icon">chevron_right</span></Link></div>
          <div className="v hot"><Proof metric="value_at_risk">{num(n.priority_tnd)}</Proof><small>TND</small></div>
          <div className="s">Value × churn × (1 + gravity)</div>
        </div>
        <div>
          <div className="k">Expected churners</div>
          <div className="v"><Proof metric="churn_expected">{num(n.churn_expected)}</Proof></div>
          <div className="s">Sum of churn probabilities</div>
        </div>
        <div>
          <div className="k">Not evaluated<Link href="/trust">Data quality<span className="icon">chevron_right</span></Link></div>
          <div className="v" style={{ color: 'var(--text-2)' }}><Proof metric="not_evaluated">{num(n.customers - n.measured)}</Proof></div>
          <div className="s">No QoE yet, never averaged in</div>
        </div>
      </div>
    </section>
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
  const { filters, setFilter, meta } = useFilters();
  const q = useApi('/dashboard', filters);
  const openVerdict = (v) => {
    if (v === 'network') { router.push('/priorities'); return; }
    setFilter('verdict', v); router.push('/customers');
  };
  const tl = useApi('/timeline', { product: filters.product });
  const [hotVerdict, setHotVerdict] = useState(null);

  return (
    <Layout title="Executive overview">
      <Async q={q} lines={16}>
        {(d) => (
          <>
            <ScoreHero d={d} period={meta?.period} />

            <div className="nv-box">
              <h2><span className="icon">timeline</span>The year, week by week<span className="caption ms-auto">National · {filters.product ? (filters.product === 'maxbox' ? 'Maxbox' : 'Mobile') : 'all product lines'} · measured customers</span></h2>
              <Async q={tl} lines={6}>
                {(t) => (t.rows.length ? <Timeline key={filters.product || 'all'} rows={t.rows} /> : <Empty icon="timeline">The weekly series appears when timeline_national is built.</Empty>)}
              </Async>
              {tl.data?.forecast_note && <div className="caption mt-2"><span className="icon" style={{ fontSize: 14, verticalAlign: -2 }}>schedule</span> {tl.data.forecast_note}</div>}
            </div>

            <div className="row g-3">
              <div className="col-7">
                <div className="nv-box">
                  <h2><span className="icon">location_on</span>Governorates to look at first<Link href="/zones" className="ms-auto" style={{ fontSize: 13 }}>Open the map →</Link></h2>
                  <table className="nv-table">
                    <thead><tr><th>Governorate</th><th className="num">Below 65</th><th className="num">Impacted</th><th className="num">Score</th><th className="num">Trend</th><th className="num">Value at risk</th></tr></thead>
                    <tbody>
                      {d.top_zones.map((z) => (
                        <tr key={z.id} className="click" onClick={() => router.push(`/zones?g=${z.id}`)}>
                          <td><strong>{z.name}</strong></td>
                          <td className="num"><BucketChip bucket={z.bucket} share={z.share_below_65} /></td>
                          <td className="num">{num(z.below_65)}</td>
                          <td className="num"><ScoreChip value={z.mean_score} /></td>
                          <td className="num mono" style={{ color: z.trend < 0 ? 'var(--bad)' : 'var(--good)' }}>{trend(z.trend)}</td>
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
                        <span className="icon">{NEXT_STEP[r.verdict][1]}</span>
                        <span className="who"><b>{VERDICTS[r.verdict].owner === '—' ? 'Nobody yet' : VERDICTS[r.verdict].owner}</b><small>{NEXT_STEP[r.verdict][0]}</small></span>
                        <strong>{num(r.n)}</strong>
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
        )}
      </Async>
    </Layout>
  );
}
