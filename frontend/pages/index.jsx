import Link from 'next/link';
import { useRouter } from 'next/router';
import Layout from '@/components/layout/Layout';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { VERDICTS, grid, isNum, num, pct, tnd, trend } from '@/lib/format';
import { Async, Empty } from '@/components/ui/States';
import { BucketChip, ScoreChip } from '@/components/ui/Chips';
import Tile from '@/components/ui/Tile';
import Proof from '@/components/ui/Proof';
import VerdictBar from '@/components/charts/VerdictBar';
import Timeline from '@/components/charts/Timeline';
import ActionPlan from '@/components/lists/ActionPlan';

const TILE_NOTES = {
  global: '0.4 behaviour · 0.2 QoS · 0.4 QoE',
  qoe: null,
  qos: 'Home-site network score',
  behaviour: 'Usage, recharges, stability',
};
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

function Stat({ icon, label, value, sub, link, metric }) {
  return (
    <div className="nv-stat">
      <div className="top"><span>{label}</span><span className="icon">{icon}</span></div>
      <div className="big"><Proof metric={metric}>{value}</Proof></div>
      <div className="sub">{sub}</div>
      {link}
    </div>
  );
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
            <div className="caption text-uppercase fw-semibold" style={{ letterSpacing: '.08em' }}>{k.label}</div>
            {k.forecast && (
              <div className="d-flex align-items-baseline gap-2 mt-1">
                <strong className="big">{k.forecast.value}</strong><span className="caption">{k.unit} in {PERIOD(k.forecast.period)}</span>
              </div>
            )}
            {k.forecast?.low != null && <div className="caption">range {k.forecast.low} – {k.forecast.high} {k.unit}</div>}
            {k.backtest && (
              <div className="nv-pred-check">
                <span className="icon">fact_check</span>
                <span>Checked on {PERIOD(k.backtest.period)}: predicted <b>{k.backtest.predicted}</b>, observed <b>{k.backtest.observed}</b>
                  {k.backtest.inside_range_pct != null && <> · {k.backtest.inside_range_pct} % of zones inside the range</>}</span>
              </div>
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
  const { filters, setFilter } = useFilters();
  const q = useApi('/dashboard', filters);
  const openVerdict = (v) => {
    if (v === 'network') { router.push('/priorities'); return; }
    if (v === 'low_usage') { router.push('/zones'); return; }
    setFilter('verdict', v); router.push('/customers');
  };
  const tl = useApi('/timeline', { product: filters.product });
  const pred = useApi('/predictive', { product: filters.product, gov: filters.gov });

  return (
    <Layout title="Executive overview">
      <Async q={q} lines={16}>
        {(d) => (
          <>
            <div className="nv-tiles">
              {d.tiles.map((t) => (
                <Proof key={t.key} metric={TILE_METRIC[t.key]} block>
                  <Tile label={t.label} value={t.score} share={t.share_below_65} delta={t.trend}
                    coverage={t.key === 'qoe' ? d.national.coverage : null} note={TILE_NOTES[t.key]} />
                </Proof>
              ))}
            </div>

            <div className="row g-3 mb-3">
              <div className="col-8">
                <div className="nv-box h-100 mb-0">
                  <h2><span className="icon">timeline</span>The year, week by week<span className="caption ms-auto">{tl.data?.scope === 'Network, all sites' ? 'Network, all sites' : `National, ${filters.product ? (filters.product === 'maxbox' ? 'Maxbox' : 'Mobile') : 'all product lines'} · measured customers`}</span></h2>
                  <Async q={tl} lines={6}>
                    {(t) => (t.rows.length ? <Timeline key={filters.product || 'all'} rows={t.rows} labels={t.labels} forecast={t.forecast} effects={t.events} /> : <Empty icon="timeline">The weekly series appears when timeline_national is built.</Empty>)}
                  </Async>
                  {tl.data?.note && <div className="caption mt-2">{tl.data.note}</div>}
                  {tl.data?.forecast_note && <div className="caption mt-2"><span className="icon" style={{ fontSize: 14, verticalAlign: -2 }}>schedule</span> {tl.data.forecast_note}</div>}
                </div>
              </div>
              <div className="col-4">
                <div className="nv-stats2">
                  <Stat metric="below_65" icon="sentiment_dissatisfied" label="Below 65" value={num(d.national.below_65)}
                    sub={`${pct(d.national.share_below_65)} of ${num(d.national.measured)} measured`}
                    link={<Link href="/customers">Target list<span className="icon">chevron_right</span></Link>} />
                  <Stat metric="value_at_risk" icon="payments" label="Value at risk" value={tnd(d.national.priority_tnd)}
                    sub="Value × churn × (1 + gravity)"
                    link={<Link href="/priorities">Fix-first<span className="icon">chevron_right</span></Link>} />
                  <Stat metric="churn_expected" icon="person_remove" label="Expected churners" value={num(d.national.churn_expected)}
                    sub="Sum of churn probabilities" />
                  <Stat metric="not_evaluated" icon="visibility_off" label="Not evaluated" value={num(d.national.customers - d.national.measured)}
                    sub="No QoE: never averaged"
                    link={<Link href="/trust">Data quality<span className="icon">chevron_right</span></Link>} />
                </div>
              </div>
            </div>

            {pred.data?.kpis?.length > 0 && <Predictive d={pred.data} />}

            <div className="row g-3 mb-3">
              <div className="col-7">
                <div className="nv-box h-100 mb-0">
                  <h2><span className="icon">grid_view</span>QoE by usage and product line</h2>
                  <UsageMatrix usages={d.usages} matrix={d.matrix} />
                  <div className="caption mt-2">Mean QoE of the measured customers; the small figure is how many were observed. Grey “n.e.”: not observed, never averaged.</div>
                </div>
              </div>
              <div className="col-5">
                <div className="nv-box h-100 mb-0">
                  <h2><span className="icon">alt_route</span>Who owns the problem?</h2>
                  <VerdictBar rows={d.verdicts} />
                  <div className="nv-owners">
                    {d.verdicts.filter((r) => r.n > 0).map((r) => (
                      <button key={r.verdict} type="button" className="nv-owner" style={{ '--c': VERDICTS[r.verdict].c }}
                        disabled={r.verdict === 'undetermined'} onClick={() => openVerdict(r.verdict)}>
                        <span className="icon">{NEXT_STEP[r.verdict][1]}</span>
                        <span className="who"><b>{VERDICTS[r.verdict].owner === '—' ? 'Nobody yet' : VERDICTS[r.verdict].owner}</b><small>{NEXT_STEP[r.verdict][0]}</small></span>
                        <strong>{num(r.n)}</strong>
                        {r.verdict !== 'undetermined' && <span className="icon go">chevron_right</span>}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </div>

            <div className="row g-3">
              <div className="col-7">
                <div className="nv-box h-100 mb-0">
                  <h2><span className="icon">location_on</span>Governorates to look at first<Link href="/zones" className="ms-auto" style={{ fontSize: 13 }}>Open the map</Link></h2>
                  <table className="nv-table">
                    <thead><tr><th>Governorate</th><th className="num">Below 65</th><th className="num">Impacted</th><th className="num">Score</th>{d.top_zones.some((z) => z.trend != null) && <th className="num">Trend</th>}<th className="num">Value at risk</th></tr></thead>
                    <tbody>
                      {d.top_zones.map((z) => (
                        <tr key={z.id} className="click" onClick={() => router.push(`/zones?g=${z.id}`)}>
                          <td><strong>{z.name}</strong></td>
                          <td className="num"><BucketChip bucket={z.bucket} share={z.share_below_65} /></td>
                          <td className="num">{num(z.below_65)}</td>
                          <td className="num"><ScoreChip value={z.mean_score} /></td>
                          {d.top_zones.some((x) => x.trend != null) && <td className="num mono" style={{ color: z.trend < 0 ? 'var(--bad)' : 'var(--good)' }}>{trend(z.trend)}</td>}
                          <td className="num">{tnd(z.priority_tnd)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
              <div className="col-5">
                <div className="nv-box h-100 mb-0">
                  <h2><span className="icon">task_alt</span>Action plan<Link href="/priorities" className="ms-auto" style={{ fontSize: 13 }}>All actions</Link></h2>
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
