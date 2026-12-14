import { useState } from 'react';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { date, grid, isNum, pct, prob, score, tnd, trend } from '@/lib/format';
import { Async, Empty } from '@/components/ui/States';
import { PanelSkeleton } from '@/components/ui/Skeleton';
import { ScoreChip, Tag, VerdictChip } from '@/components/ui/Chips';
import { Ring } from '@/components/ui/Tile';
import ScoreParts from '@/components/charts/ScoreParts';
import ActionDialog from '@/components/ui/ActionDialog';

const USAGES = {
  mobile: [['voice', 'Voice', 'call', 30], ['data', 'Data', 'swap_vert', 50], ['video', 'Video', 'smart_display', 20]],
  maxbox: [['access', 'Access', 'router', 40], ['data', 'Data', 'swap_vert', 40], ['video', 'Video', 'smart_display', 20]],
};

/** QoE per usage of the customer's line; a usage not observed shows n.e. and is left out of the mean. */
function UsageQoE({ c }) {
  if (c.qoe == null) return null;
  return (
    <div className="mt-3">
      <h3>QoE by usage</h3>
      {USAGES[c.product].map(([k, label, icon, w]) => {
        const v = c[`qoe_${k}`];
        const g = grid(v);
        return (
          <div key={k} className="nv-usage">
            <span className="icon">{icon}</span>
            <span className="lbl">{label}<small>{w} %</small></span>
            <div className="track">{isNum(v) && <div className="fill" style={{ width: `${v}%`, background: g.c }} />}<i style={{ left: '65%' }} /></div>
            <strong className="nv-ink" style={{ '--c': g.c }}>{isNum(v) ? Math.round(v) : 'n.e.'}</strong>
          </div>
        );
      })}
      <div className="caption">Weights of the {c.product === 'maxbox' ? 'Maxbox' : 'mobile'} QoE; the tick marks 65. A usage not observed is left out, not counted as 0.</div>
    </div>
  );
}

// Readable names for the churn model's inputs (M2). Unknown ones fall back to the raw name.
const FEATURES = {
  flag_facturation: 'Billing issue flag', data_vs_max6: 'Data use vs its 6-month peak', life_time: 'Months as a customer',
  total_usage_data: 'Data volume', contract_status: 'Contract status', total_in: 'Incoming traffic', total_in_mean6: 'Incoming traffic, 6-month mean',
  incoming_contacts: 'Contacts to customer care', total_contacts: 'All contacts', flag_30: '30-day inactivity flag', at_risk: 'At-risk line',
};
const feat = (f) => FEATURES[f] || f.replace(/_/g, ' ');
const featValue = (v) => { const n = Number(v); return Number.isFinite(n) ? (Math.abs(n) >= 1000 ? n.toExponential(1) : String(Math.round(n * 100) / 100)) : v; };

/** Top inputs pushing the churn probability up, from the model's explanation. Association, not cause. */
function ChurnReasons({ reasons }) {
  if (!reasons?.length) return null;
  const max = Math.max(...reasons.map((r) => Math.abs(r.push)), 0.001);
  return (
    <div className="mt-2">
      <div className="caption mb-1">Why the churn model flags this line</div>
      {reasons.map((r) => (
        <div key={r.feature} className="nv-reason">
          <span className="lbl" title={r.feature}>{feat(r.feature)}<small>value {featValue(r.value)}</small></span>
          <div className="track"><div className="fill" style={{ width: `${(100 * Math.abs(r.push)) / max}%` }} /></div>
          <strong>+{r.push.toFixed(2)}</strong>
        </div>
      ))}
      <div className="caption">Contribution to the model&apos;s score for this line. It shows what the model reacts to, not a proven cause.</div>
    </div>
  );
}

/** M5 segment: who the customer resembles and the one action that goes with it. */
function Segment({ id, segments }) {
  const s = segments?.find((x) => x.id === id);
  if (!id || !s) return null;
  const rank = Number(id.slice(1, 2));
  return (
    <div className="nv-box flat">
      <div className="d-flex justify-content-between align-items-center mb-2">
        <h3 className="mb-0">Segment</h3>
        <span className="nv-seg-tag" style={{ '--c': rank >= 7 ? '#ef5350' : rank >= 5 ? '#ff9100' : rank >= 3 ? '#ffd54f' : '#4caf50' }}>{id.slice(0, 2)} · {s.name}</span>
      </div>
      <div className="caption mb-2">{s.who}</div>
      <div className="nv-kv"><span>Action</span><strong className="text-end">{s.action}</strong></div>
      <div className="caption mt-1">Segments rank the risk of a technical contact next month (M5); S1 lowest, S8 highest.</div>
    </div>
  );
}

export default function CustomerCard({ customerRef, onClose, onToast }) {
  const q = useApi(`/customers/${encodeURIComponent(customerRef)}`);
  const { meta } = useFilters();
  const [dialog, setDialog] = useState(false);

  return (
    <Async q={q} skeleton={<PanelSkeleton tiles={3} kind="customer" />}>
      {(c) => (
        <>
          <div className="nv-phead">
            <div>
              <div className="kind">Customer {c.is_new && <Tag warn>new</Tag>}</div>
              <h2>{c.customer_ref}</h2>
              {c.token && <div className="nv-token" title="Customer token of the lot (pseudonym)"><span className="mono">{c.token}</span>
                <button type="button" className="btn-link btn p-0" aria-label="Copy the token" onClick={() => navigator.clipboard?.writeText(c.token)}><span className="icon" style={{ fontSize: 14 }}>content_copy</span></button></div>}
              <div className="caption">{c.product === 'maxbox' ? 'Maxbox' : 'Mobile'} · {c.offer_name} · {c.life_time} months</div>
            </div>
            <button type="button" className="btn-close" aria-label="Close panel" onClick={onClose} />
          </div>

          <div className="d-flex align-items-center gap-3 mb-3">
            <Ring value={c.global} size={96} />
            <div>
              {c.state === 'partial' && <div className="mb-1"><ScoreChip value={c.global} state={c.state} label /></div>}
              {c.global != null && c.global_prev != null && <div className="mono" style={{ color: c.global < c.global_prev ? 'var(--bad)' : 'var(--good)', fontWeight: 600 }}>{trend(c.global - c.global_prev)} vs previous month</div>}
              <div className="caption"><span className="icon" style={{ fontSize: 14 }}>location_on</span> {c.ville}, {c.gouvernorat} · {c.home_site}</div>
              {c.device_model && <div className="caption"><span className="icon" style={{ fontSize: 14 }}>devices</span> {c.device_model}</div>}
            </div>
          </div>
          <ScoreParts parts={c.parts} />
          {c.state === 'measured' && c.behaviour != null && c.qos != null && c.qoe != null && (
            <div className="caption mono mt-1">= 0.4 × {c.behaviour.toFixed(1)} + 0.2 × {c.qos.toFixed(1)} + 0.4 × {c.qoe.toFixed(1)} = <strong style={{ color: 'var(--text)' }}>{c.global.toFixed(1)}</strong></div>
          )}
          <UsageQoE c={c} />

          {c.promise_gap != null && (
            <div className="mt-3">
              <h3>Promise gap</h3>
              <div className="nv-hbar" style={{ gridTemplateColumns: '120px 1fr 54px' }}>
                <span style={{ color: 'var(--text-2)' }}>Received vs sold</span>
                <div className="track"><div className="fill" style={{ width: `${Math.min(100, c.promise_gap * 100)}%`, background: c.promise_gap < 0.5 ? '#cd3c14' : c.promise_gap < 0.8 ? '#ff7900' : '#32c832' }} /></div>
                <strong className="num">{pct(c.promise_gap * 100, 0)}</strong>
              </div>
            </div>
          )}

          <div className="nv-box flat mt-3">
            <div className="d-flex justify-content-between align-items-center mb-2">
              <h3 className="mb-0">Triage</h3>
              <VerdictChip verdict={c.verdict} probable />
            </div>
            <ul className="ps-3 nv-why mb-2">{c.evidence.lines.map((l) => <li key={l}>{l}</li>)}</ul>
            <div className="nv-kv"><span>Owner</span><strong>{c.owner}</strong></div>
            <div className="nv-kv"><span>Next action</span><strong className="text-end">{c.action}</strong></div>
          </div>

          <Segment id={c.segment} segments={meta?.segments} />
          {(c.trajectory || c.bad_start_reasons) && (
            <div className="nv-box flat">
              <h3>Journey</h3>
              {c.trajectory && <div className="nv-kv"><span>Usage trajectory</span><strong>{c.trajectory}</strong></div>}
              {c.break_month && <div className="nv-kv"><span>Pattern broke in</span><strong>{new Date(`${String(c.break_month).slice(0, 4)}-${String(c.break_month).slice(4)}-01`).toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })}</strong></div>}
              {c.bad_start && c.bad_start_reasons && <div className="mt-2"><div className="caption mb-1">Bad start, because:</div><ul className="ps-3 nv-why mb-0">{c.bad_start_reasons.split(';').map((r) => <li key={r} className="caption">{r.trim()}</li>)}</ul></div>}
            </div>
          )}

          <div className="nv-box flat">
            <h3>Value at risk</h3>
            <div className="nv-kv"><span>Churn probability</span><strong>{prob(c.churn_p)}</strong></div>
            <div className="nv-kv"><span>Value over 12 months{c.value_is_assumed ? <span className="caption"> · assumed price</span> : null}</span><strong>{tnd(c.priority.value_12m)}</strong></div>
            <div className="nv-kv"><span>Gravity (QoE {score(c.qoe)})</span><strong>{c.priority.gravity}</strong></div>
            <div className="nv-kv total"><span>Priority</span><strong>{tnd(c.priority.p_tnd)}</strong></div>
            <div className="caption mt-1">{c.priority.rule}</div>
            <ChurnReasons reasons={c.churn_reasons} />
          </div>

          <div className="mb-3">
            <h3>Contacts · {c.complaints.length}</h3>
            {c.complaints.length === 0 ? <Empty icon="volume_off">No contact recorded: a silent customer if the score is low.</Empty> : (
              <table className="nv-table">
                <thead><tr><th>Date</th><th>Family</th><th>Measurement</th></tr></thead>
                <tbody>{c.complaints.map((k) => (
                  <tr key={k.contact_id}><td className="mono">{date(k.creation_date)}</td><td className="text-capitalize">{k.family === 'unclassified' ? 'not classified yet' : k.family}</td>
                    <td>{k.confirmed === 'confirmed' ? <Tag ok>confirmed</Tag> : k.confirmed === 'not_confirmed' ? <Tag>not confirmed</Tag> : k.confirmed === 'not_measurable' ? <span className="caption">not measurable</span> : <span className="caption">—</span>}</td></tr>
                ))}</tbody>
              </table>
            )}
          </div>

          <div className="nv-actions">
            <button type="button" className="btn btn-primary" onClick={() => setDialog(true)}><span className="icon">add_task</span>Create action</button>
          </div>
          <div className="caption">Source: customer_scores, complaints. Verdicts are probable, associated with the measurements, not proven causes.</div>

          {dialog && (
            <ActionDialog kind="customer" target={c.customer_ref} title={c.action} owner={c.owner}
              detail={{ verdict: c.verdict, score: Math.round(c.global ?? 0), priority_tnd: c.priority.p_tnd }}
              onClose={() => setDialog(false)} onDone={(r) => onToast?.(`Action #${r.id} created, to validate`)} />
          )}
        </>
      )}
    </Async>
  );
}
