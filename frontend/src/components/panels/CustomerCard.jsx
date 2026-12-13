import { useState } from 'react';
import { useApi } from '@/lib/useApi';
import { date, pct, prob, score, tnd, trend } from '@/lib/format';
import { Async } from '@/components/ui/States';
import { ScoreChip, Tag, VerdictChip } from '@/components/ui/Chips';
import ScoreParts from '@/components/charts/ScoreParts';
import ActionDialog from '@/components/ui/ActionDialog';

export default function CustomerCard({ customerRef, onClose, onToast }) {
  const q = useApi(`/customers/${encodeURIComponent(customerRef)}`);
  const [dialog, setDialog] = useState(false);

  return (
    <Async q={q} lines={14}>
      {(c) => (
        <>
          <div className="d-flex justify-content-between align-items-start">
            <div>
              <div className="caption text-uppercase">Customer</div>
              <h2 className="mb-1">{c.customer_ref} {c.is_new && <Tag>new</Tag>}</h2>
              <div className="caption">{c.product === 'maxbox' ? 'Maxbox' : 'Mobile'} · {c.offer_name} · {c.ville}, {c.gouvernorat} · site {c.home_site} · {c.device_model} · {c.life_time} months</div>
            </div>
            <button type="button" className="btn-close" aria-label="Close panel" onClick={onClose} />
          </div>

          <div className="d-flex align-items-center gap-3 my-3">
            <span style={{ fontSize: '2rem', fontWeight: 700 }} className="mono">{c.global == null ? 'n.e.' : Math.round(c.global)}<small className="caption" style={{ fontSize: '1rem' }}>/100</small></span>
            <ScoreChip value={c.global} state={c.state} label />
            <span className="mono" title="Change against the previous period">{trend(c.global - c.global_prev)}</span>
          </div>
          <ScoreParts parts={c.parts} />

          {c.promise_gap != null && (
            <div className="mt-3">
              <h3>Promise gap</h3>
              <div className="nv-hbar" style={{ gridTemplateColumns: '120px 1fr 60px' }}>
                <span>Received vs sold</span>
                <div className="track"><div className="fill" style={{ width: `${Math.min(100, c.promise_gap * 100)}%`, background: c.promise_gap < 0.5 ? '#cd3c14' : c.promise_gap < 0.8 ? '#ff7900' : '#50be87' }} /></div>
                <span className="num">{pct(c.promise_gap * 100, 0)}</span>
              </div>
            </div>
          )}

          <div className="nv-box mt-3 mb-3">
            <div className="d-flex justify-content-between align-items-center mb-2">
              <h3 className="mb-0">Triage</h3>
              <VerdictChip verdict={c.verdict} />
            </div>
            <ul className="ps-3 mb-2">{c.evidence.lines.map((l) => <li key={l}>{l}</li>)}</ul>
            <div><strong>Owner:</strong> {c.owner}</div>
            <div><strong>Next action:</strong> {c.action}</div>
          </div>

          <div className="nv-box mb-3">
            <h3>Value at risk</h3>
            <div className="d-flex justify-content-between"><span>Churn probability</span><strong>{prob(c.churn_p)}</strong></div>
            <div className="d-flex justify-content-between"><span>Value over 12 months</span><strong>{tnd(c.priority.value_12m)}</strong></div>
            <div className="d-flex justify-content-between"><span>Gravity (from QoE {score(c.qoe)})</span><strong>{c.priority.gravity}</strong></div>
            <div className="d-flex justify-content-between border-top mt-2 pt-2"><span>Priority</span><strong>{tnd(c.priority.p_tnd)}</strong></div>
            <div className="caption mt-1">{c.priority.rule}</div>
          </div>

          <div className="mb-3">
            <h3>Contacts, last 3 months ({c.complaints.length})</h3>
            {c.complaints.length === 0 ? <p className="caption mb-0">No contact recorded: a silent customer if the score is low.</p> : (
              <table className="nv-table">
                <thead><tr><th>Date</th><th>Family</th><th>Measurement</th></tr></thead>
                <tbody>{c.complaints.map((k) => (
                  <tr key={k.contact_id}><td>{date(k.creation_date)}</td><td>{k.family}</td>
                    <td>{k.confirmed === 'confirmed' ? <Tag ok>confirmed by measurement</Tag> : k.confirmed === 'not_confirmed' ? <Tag>not confirmed</Tag> : k.confirmed === 'not_measurable' ? <span className="caption">not measurable</span> : <span className="caption">—</span>}</td></tr>
                ))}</tbody>
              </table>
            )}
          </div>

          <div className="d-flex gap-2 mb-3">
            <button type="button" className="btn btn-primary btn-sm" onClick={() => setDialog(true)}>Create action</button>
          </div>
          <div className="caption">Source: customer_scores, complaints. Verdicts are probable and associated with the measurements, not proven causes.</div>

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
