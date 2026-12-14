import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { useApi } from '@/lib/useApi';
import { VERDICTS, num, tnd } from '@/lib/format';
import { Async, Empty, ErrorAlert } from '@/components/ui/States';
import { TwinSkeleton } from '@/components/ui/Skeleton';
import { Tag } from '@/components/ui/Chips';
import ActionDialog from '@/components/ui/ActionDialog';

const range = (r, f = num) => (r.low === r.high ? f(r.mid) : `${f(r.low)}–${f(r.high)}`);
const months = (v) => (v == null ? 'no gain' : v > 120 ? 'over 10 years' : v < 1 ? 'under a month' : `${Math.round(v)} months`);
// "saturation note 69.8" from the twin: the saturation score of the site, 0 to 100
const issue = (s) => String(s || '').replace(/note/i, 'score').replace(/^./, (c) => c.toUpperCase());
// where unhappy customers go when the network is not their cause (same steps as the Priorities list)
const NOT_NETWORK = {
  customer_side: ['Call back with a plan offer', 'Customer care'], device: ['Device or box offer', 'Commercial'],
  low_usage: ['Usage offer', 'Marketing'], undetermined: ['Look closer before acting', 'nobody yet'],
};
/** What a fix buys, in one line: customers lifted when some can be, else the network score it adds. */
const gainLine = (f) => {
  if (f.blocked?.length) return 'blocked';
  const c = f.customers; const g = f.network?.health_gain;
  const lift = c.network_below_65 > 0 && c.helped.high > 0 ? `lifts ${range(c.helped)} of ${c.network_below_65}` : null;
  return [lift || (g != null ? `network score ${g >= 0 ? '+' : ''}${g.toFixed(1)}` : null), tnd(f.cost_tnd), f.fix.capex ? 'capex' : null].filter(Boolean).join(' · ');
};
const FIX_ICONS = { load_rebalancing: 'swap_horiz', neighbor_optimization: 'hub', neighbour_optimisation: 'hub', tilt: 'settings_input_antenna', add_band: 'add_circle', add_sector: 'cell_tower' };

function KpiRow({ label, before, after, unit = '', better = 'down', digits = 1 }) {
  const delta = after - before;
  const good = better === 'down' ? delta < 0 : delta > 0;
  const max = Math.max(before, after, 1);
  return (
    <div className="nv-twin-kpi">
      <span className="lbl">{label}</span>
      <div className="bars">
        <div className="b before" style={{ width: `${(100 * before) / max}%` }} />
        <div className="b after" style={{ width: `${(100 * after) / max}%` }} />
      </div>
      <span className="mono">{before.toFixed(digits)}{unit} → <strong>{after.toFixed(digits)}{unit}</strong></span>
      <span className="mono" style={{ color: Math.abs(delta) < 0.05 ? 'var(--muted)' : good ? 'var(--good)' : 'var(--bad)', fontWeight: 600 }}>{delta > 0 ? '+' : ''}{delta.toFixed(digits)}</span>
    </div>
  );
}

function Result({ r: initial, site, onToast }) {
  const [r, setR] = useState(initial);
  const [cost, setCost] = useState(String(initial.cost_tnd ?? ''));
  const [error, setError] = useState(null);
  const [dialog, setDialog] = useState(false);
  useEffect(() => { setR(initial); setCost(String(initial.cost_tnd ?? '')); }, [initial]);

  const recompute = async () => {
    setError(null);
    try { setR(await api.post('/twin/simulate', { site, fix: r.fix.id, cost_tnd: Number(cost) })); } catch (e) { setError(e); }
  };

  if (r.blocked?.length) return <ErrorAlert error={r.blocked.join(' ')} />;
  const { network: n, customers: c } = r;
  return (
    <>
      <ErrorAlert error={error} />
      <h3 className="mt-3">{r.engine === 'cells' ? 'Network, 4G cells (22 Nov – 10 Dec)' : 'Network, busy hour'}{r.engine === 'cells' && <span className="nv-m7">per cell</span>}</h3>
      <KpiRow label="PRB load" before={n.before.prb_load} after={n.after.prb_load} unit=" %" />
      <KpiRow label="CQI" before={n.before.cqi} after={n.after.cqi} better="up" />
      <KpiRow label="Throughput" before={n.before.throughput_mbps} after={n.after.throughput_mbps} unit=" Mb/s" better="up" />
      <KpiRow label={n.health_label || 'Site health'} before={n.before.health} after={n.after.health} better="up" />
      <div className="nv-twin-note">
        {issue(n.before.issue)} → {String(n.after.issue || '').replace(/^.*?([\d.]+)$/, '$1')}
        {n.cells && ` · fix applied to ${n.cells.in_scope} of ${n.cells.total} 4G cells`}
        {n.band && ` · ${n.band}`}{n.tilt != null && `, tilt ${n.tilt}°`}
        {r.confidence != null && ` · confidence ${Math.round(r.confidence * 100)} %`}
        {n.ranges && ` · network score after ${n.ranges.network_score_after[0]}–${n.ranges.network_score_after[1]}`}
      </div>

      {r.transfer?.notes && (
        <>
          <h3 className="mt-3">Customer QoE notes <span className="nv-m7">M7 model</span></h3>
          <KpiRow label="Throughput" before={r.transfer.notes.throughput[0]} after={r.transfer.notes.throughput[1]} better="up" />
          <KpiRow label="Latency" before={r.transfer.notes.latency[0]} after={r.transfer.notes.latency[1]} better="up" />
          <KpiRow label="Reliability" before={r.transfer.notes.reliability[0]} after={r.transfer.notes.reliability[1]} better="up" />
          <div className="caption">Predicted from the site's 4G KPIs before and after the fix; QoE gain {r.transfer.qoe_delta > 0 ? '+' : ''}{r.transfer.qoe_delta} for network-verdict customers. Held-out-site R²: {Object.entries(r.transfer.r2_held_out_sites || {}).map(([k, v]) => `${k} ${v}`).join(', ')}.</div>
        </>
      )}

      <h3 className="mt-3">Customers</h3>
      <div className="cvx-cells mini nv-twin-cells">
        <div className="cvx-cell"><span className="lbl">Below 65 now</span><div className="val"><strong>{num(c.below_65_now)}</strong><small>of {num(c.measured)}</small></div></div>
        <div className="cvx-cell"><span className="lbl">Network cause</span><div className="val"><strong>{num(c.network_below_65)}</strong><small>can be lifted</small></div></div>
        <div className="cvx-cell"><span className="lbl">Lifted above 65</span><div className="val"><strong>{range(c.helped)}</strong></div></div>
      </div>
      {c.improved && c.improved.high > 0 && <p className="nv-twin-note">QoE improves for {range(c.improved)} customers, by {c.qoe_gain_helped?.[0]} to {c.qoe_gain_helped?.[1]} points each.</p>}

      <h3>Money</h3>
      <div className="nv-kv"><span>{r.value_label || 'Value protected, 12 months'}</span><strong>{range(r.value_protected_tnd, tnd)}</strong></div>
      {r.value_basis === 'value_lifted' && <p className="nv-twin-note mb-2">No churn avoided is counted: the churn model found no link with the network.</p>}
      <div className="nv-kv align-items-center">
        <span>Cost <Tag warn>assumption</Tag></span>
        <span className="d-flex align-items-center gap-2">
          <input className="form-control form-select-sm text-end" style={{ width: 110 }} value={cost} onChange={(e) => setCost(e.target.value.replace(/[^\d.]/g, ''))} onKeyDown={(e) => e.key === 'Enter' && recompute()} aria-label="Cost in TND" />
          <span className="caption">TND</span>
          <button type="button" className="btn btn-sm btn-outline-secondary" onClick={recompute}>Apply</button>
        </span>
      </div>
      <div className="nv-kv total"><span>Payback</span><strong>{months(r.payback_months.low) === months(r.payback_months.high) ? months(r.payback_months.mid) : `${months(r.payback_months.low)} to ${months(r.payback_months.high)}`}</strong></div>

      {(r.warnings?.length > 0 || !r.plausibility.valid) && (
        <div className="nv-rule mt-3"><span className="icon">warning</span><span>{[...r.warnings, ...r.plausibility.reasons].join(' ')}</span></div>
      )}
      <details className="mt-2">
        <summary className="caption" style={{ cursor: 'pointer' }}>Assumptions ({r.assumptions.length}) · plausibility {r.plausibility.score}/100</summary>
        <ul className="ps-3 nv-why mt-2">{r.assumptions.map((a) => <li key={a} className="caption">{a}</li>)}</ul>
      </details>

      <div className="nv-actions">
        <button type="button" className="btn btn-primary" onClick={() => setDialog(true)}><span className="icon">add_task</span>Create action from this fix</button>
      </div>
      {dialog && (
        <ActionDialog kind="site" target={site} title={`${r.fix.name} on ${site}`} owner="Radio team"
          detail={{ fix: r.fix.name, customers_lifted: range(c.helped), cost_tnd: r.cost_tnd, payback: months(r.payback_months.mid), label: 'Simulation, hypothesis' }}
          onClose={() => setDialog(false)} onDone={(row) => onToast?.(`Action #${row.id} created, to validate`)} />
      )}
    </>
  );
}

export default function TwinPanel({ site, verdict, onToast }) {
  const [anyway, setAnyway] = useState(false);
  const q = useApi(`/twin/${encodeURIComponent(site)}`);
  const [pick, setPick] = useState(null);
  return (
    <Async q={q} skeleton={<TwinSkeleton />}>
      {(p) => {
        const chosen = pick || p.recommended || p.fixes[0]?.fix.id;
        const r = p.fixes.find((f) => f.fix.id === chosen);
        const c0 = p.fixes[0]?.customers;
        // nobody below 65 has a network cause: say it first, and keep the network fixes behind one click
        const noNet = c0 && c0.network_below_65 === 0;
        const [step, owner] = NOT_NETWORK[verdict] || NOT_NETWORK.undetermined;
        return (
          <>
            {noNet ? (
              <div className="nv-twin-verdict">
                <strong>A network fix won't help here</strong>
                <p>None of the {num(c0.below_65_now)} customers below 65 on this site has a network cause{verdict && VERDICTS[verdict] ? <>: most point to <b>{VERDICTS[verdict].label.toLowerCase()}</b></> : ''}.</p>
                <p>Next step: <b>{step}</b> ({owner}).</p>
                {!anyway && <button type="button" className="cvx-btn" onClick={() => setAnyway(true)}>Simulate a network fix anyway</button>}
              </div>
            ) : p.reason && <div className="nv-twin-verdict soft"><p>{p.reason}</p></div>}
            {(!noNet || anyway) && <>
            <p className="nv-twin-note"><b>Simulation, a hypothesis:</b> ranges come from each fix's recovery rate, not from a measurement.</p>
            <div className="nv-fixes" role="radiogroup" aria-label="Fix">
              {p.fixes.map((f) => (
                <button key={f.fix.id} type="button" role="radio" aria-checked={chosen === f.fix.id} className={`nv-fix${chosen === f.fix.id ? ' on' : ''}`} onClick={() => setPick(f.fix.id)}>
                  <span className="icon">{FIX_ICONS[f.fix.id] || 'build'}</span>
                  <span className="name">{f.fix.name}{p.recommended === f.fix.id && <Tag ok>recommended</Tag>}</span>
                  <span className="gain">{gainLine(f)}</span>
                </button>
              ))}
            </div>
            {r ? <Result r={r} site={site} onToast={onToast} /> : <Empty>No fix available.</Empty>}
            </>}
          </>
        );
      }}
    </Async>
  );
}
