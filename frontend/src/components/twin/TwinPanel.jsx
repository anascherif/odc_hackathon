import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { useApi } from '@/lib/useApi';
import { num, tnd } from '@/lib/format';
import { Async, Empty, ErrorAlert } from '@/components/ui/States';
import { Tag } from '@/components/ui/Chips';
import ActionDialog from '@/components/ui/ActionDialog';

const range = (r, f = num) => (r.low === r.high ? f(r.mid) : `${f(r.low)}–${f(r.high)}`);
const months = (v) => (v == null ? 'no gain' : v > 120 ? 'over 10 years' : v < 1 ? 'under a month' : `${Math.round(v)} months`);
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
      <div className="caption">
        {n.before.issue} → {n.after.issue}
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
      <div className="nv-figs" style={{ gridTemplateColumns: `repeat(${c.improved ? 4 : 3}, 1fr)`, marginTop: 0 }}>
        <div><div className="caption">{c.basis === 'QoE' ? 'QoE below 65 now' : 'Below 65 now'}</div><div className="fig" style={{ color: 'var(--bad)' }}>{num(c.below_65_now)}</div><div className="caption">{c.network_below_65} network verdict</div></div>
        <div><div className="caption">Below 65 after</div><div className="fig">{range(c.below_65_after)}</div><div className="caption">of {num(c.measured)} measured</div></div>
        <div><div className="caption">Lifted above 65</div><div className="fig" style={{ color: 'var(--good)' }}>{range(c.helped)}</div><div className="caption">of {c.network_below_65} reachable</div></div>
        {c.improved && <div><div className="caption">QoE improved</div><div className="fig" style={{ color: '#81d4fa' }}>{range(c.improved)}</div><div className="caption">+{c.qoe_gain_helped?.[0]}–{c.qoe_gain_helped?.[1]} pts each</div></div>}
      </div>

      <h3>Money</h3>
      <div className="nv-kv"><span>{r.value_label || 'Value protected, 12 months'}</span><strong>{range(r.value_protected_tnd, tnd)}</strong></div>
      {r.value_basis === 'value_lifted' && <div className="caption mb-2"><span className="icon" style={{ fontSize: 14, verticalAlign: -2 }}>info</span> No churn avoided is shown: the churn model found no link with the network (Gate A failed).</div>}
      <div className="nv-kv align-items-center">
        <span>Cost <Tag warn>assumption</Tag></span>
        <span className="d-flex align-items-center gap-2">
          <input className="form-control form-select-sm text-end" style={{ width: 110 }} value={cost} onChange={(e) => setCost(e.target.value.replace(/[^\d.]/g, ''))} onKeyDown={(e) => e.key === 'Enter' && recompute()} aria-label="Cost in TND" />
          <span className="caption">TND</span>
          <button type="button" className="btn btn-sm btn-outline-secondary" onClick={recompute}>Apply</button>
        </span>
      </div>
      <div className="nv-kv total"><span>Payback</span><strong>{r.payback_months.low === r.payback_months.high ? months(r.payback_months.mid) : `${months(r.payback_months.low)} to ${months(r.payback_months.high)}`}</strong></div>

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

export default function TwinPanel({ site, onToast }) {
  const q = useApi(`/twin/${encodeURIComponent(site)}`);
  const [pick, setPick] = useState(null);
  return (
    <Async q={q} lines={12}>
      {(p) => {
        const chosen = pick || p.recommended || p.fixes[0]?.fix.id;
        const r = p.fixes.find((f) => f.fix.id === chosen);
        return (
          <>
            <div className="nv-banner"><span className="icon">science</span><span><strong>Simulation, hypothesis.</strong> Not a measurement: ranges come from the fix recovery rates.</span></div>
            {p.reason && <div className="nv-rule"><span className="icon">lightbulb</span><span>{p.reason}</span></div>}
            <div className="nv-fixes" role="radiogroup" aria-label="Fix">
              {p.fixes.map((f) => (
                <button key={f.fix.id} type="button" role="radio" aria-checked={chosen === f.fix.id} className={`nv-fix${chosen === f.fix.id ? ' on' : ''}`} onClick={() => setPick(f.fix.id)}>
                  <span className="icon">{FIX_ICONS[f.fix.id] || 'build'}</span>
                  <span className="name">{f.fix.name}{p.recommended === f.fix.id && <Tag ok>recommended</Tag>}</span>
                  <span className="caption">{f.blocked?.length ? 'blocked' : `${range(f.customers.helped)} lifted · ${tnd(f.cost_tnd)}`}{f.fix.capex ? ' · CAPEX' : ''}</span>
                </button>
              ))}
            </div>
            {r ? <Result r={r} site={site} onToast={onToast} /> : <Empty>No fix available.</Empty>}
          </>
        );
      }}
    </Async>
  );
}
