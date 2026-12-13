// The customer scorecard (task F4, plan idea 3).
import { useEffect, useState } from 'react'
import { api } from '../../lib/api'
import { gridLevel, NOT_EVALUATED, VERDICTS } from '../../lib/colours'
import { fmtNum, fmtScore, fmtShare, fmtTnd } from '../../lib/format'
import { Badge, ErrorAlert, Loading } from '../common/States'

export function ScoreChip({ score, state }) {
  if (state === 'not_evaluated' || score == null) return <span className="nv-chip" style={{ background: NOT_EVALUATED.bg }}>n.e.</span>
  const g = gridLevel(score)
  return (
    <span className={`nv-chip${state === 'partial' ? ' nv-chip-partial' : ''}`} style={state === 'partial' ? undefined : { background: g.bg, color: g.fg }}>
      {Math.round(score)}/100 {state === 'partial' ? 'partial' : g.label}
    </span>
  )
}

function PartsBar({ s }) {
  const parts = [['Behaviour', s.behaviour, 0.4], ['QoS', s.qos, 0.2], ['QoE', s.qoe, 0.4]]
  return (
    <div className="nv-partsbar" aria-label="Score parts">
      {parts.map(([label, v, w]) => (
        <div key={label} style={{ flex: w, background: v == null ? NOT_EVALUATED.bg : gridLevel(v).bg }} title={`${label} (weight ${w}): ${v == null ? 'not evaluated' : `${Math.round(v)}/100`}`}>
          {label} {v == null ? 'n.e.' : Math.round(v)}
        </div>
      ))}
    </div>
  )
}

function DimRow({ label, v }) {
  return <div className="d-flex justify-content-between nv-dim"><span>{label}</span><span>{v == null ? 'n.e.' : `${Math.round(v)}/100`}</span></div>
}

export default function CustomerCard({ customerRef }) {
  const [c, setC] = useState(null)
  const [error, setError] = useState(null)
  const [open, setOpen] = useState(null)

  useEffect(() => {
    if (!customerRef) return
    const ctl = new AbortController()
    setC(null); setError(null)
    api.get(`/customers/${encodeURIComponent(customerRef)}`, null, { signal: ctl.signal }).then(setC).catch((e) => e.name !== 'AbortError' && setError(e))
    return () => ctl.abort()
  }, [customerRef])

  if (error) return <ErrorAlert error={error} />
  if (!c) return <Loading lines={10} />
  const s = c.score
  const tri = c.triage
  const dims = { data: [['Throughput', c.dimensions.data.throughput], ['Latency', c.dimensions.data.latency], ['Reliability', c.dimensions.data.reliability], ['Technology continuity', c.dimensions.data.continuity]],
    voice: [['Call setup', c.dimensions.voice.setup_success], ['Setup delay', c.dimensions.voice.setup_delay], ['No drop', c.dimensions.voice.no_drop]],
    access: [['Availability', c.dimensions.access.availability], ['Stability', c.dimensions.access.stability]], video: [] }
  const gap = c.evidence.promise_gap
  return (
    <div className="nv-card-customer">
      <header className="nv-panel-head">
        <h2 className="h5 mb-1">{c.customer_ref}</h2>
        <div className="nv-caption">{c.product === 'maxbox' ? 'Maxbox' : 'Mobile'} · {c.offer_name || '—'} · {c.type_offre || ''} · value {c.value_segment || '—'} ({fmtTnd(c.value_month)}/month{c.value_source === 'offer_price' ? ', offer price' : ''}){c.is_new ? ' · new customer' : ''}</div>
        <div className="nv-caption">{c.zone.deleg_name ? `${c.zone.deleg_name}, ${c.zone.gov_name}` : 'Zone unknown'} · site {c.zone.site_code || '—'} ({c.zone.site_source?.replaceAll('_', ' ') || '—'})</div>
      </header>

      <section className="d-flex align-items-center gap-3 mb-2">
        <ScoreChip score={s.global} state={s.state} />
        <span className="nv-caption">{s.state === 'partial' ? 'QoE not measured: behaviour and QoS only, excluded from averages' : s.state === 'not_evaluated' ? 'Not enough data to score' : 'Global = 0.4 behaviour + 0.2 QoS + 0.4 QoE'}</span>
      </section>
      <PartsBar s={s} />
      <div className="nv-caption mb-3">QoS source: {s.qos_source?.replaceAll('_', ' ') || '—'}</div>

      <section>
        <h3 className="nv-h3">Experience per usage (SmartCare 22 Nov – 10 Dec)</h3>
        {c.usages.map((u) => (
          <div key={u.usage} className="nv-usage">
            <button type="button" className="nv-usage-row" onClick={() => setOpen(open === u.usage ? null : u.usage)} aria-expanded={open === u.usage}>
              <span>{u.label}{u.proxy ? <Badge>proxy</Badge> : null}</span><ScoreChip score={u.score} state={u.score == null ? 'not_evaluated' : 'measured'} />
            </button>
            {open === u.usage ? <div className="nv-usage-dims">{dims[u.usage].length ? dims[u.usage].map(([l, v]) => <DimRow key={l} label={l} v={v} />) : <div className="nv-caption">Video is a proxy: video apps, sessions ≥ 2 MB.</div>}
              {u.usage === 'data' ? <div className="nv-caption">{c.evidence.data_sessions ?? 0} sessions · latency from {c.dimensions.data.latency_source?.replaceAll('_', ' ') || '—'}</div> : null}
              {u.usage === 'voice' ? <div className="nv-caption">{c.evidence.calls ?? 0} calls</div> : null}</div> : null}
          </div>
        ))}
      </section>

      {gap != null ? (
        <section>
          <h3 className="nv-h3">Promise gap</h3>
          <div className="nv-gap"><div style={{ width: `${Math.min(100, gap * 100)}%` }} /></div>
          <div className="nv-caption">Received {fmtNum(c.evidence.mean_thr_kbps / 1000)} Mbps on average, {Math.round(gap * 100)} % of the reference for this {c.product === 'maxbox' ? 'offer' : 'technology'}.</div>
        </section>
      ) : null}

      <section>
        <h3 className="nv-h3">Probable cause</h3>
        {tri ? (
          <div className="nv-verdict">
            <span className="nv-chip" style={{ background: VERDICTS[tri.verdict]?.colour }}>{VERDICTS[tri.verdict]?.label || tri.verdict} (probable)</span>
            <ul className="nv-bullets mt-1">
              {tri.peers != null ? <li>{tri.peers} measured customers on site {tri.top_site}, their mean QoE {tri.peers_qoe}/100</li> : null}
              {tri.site_qos != null ? <li>Site QoS over the window: {tri.site_qos}/100{tri.incident_minutes ? `, ${Math.round(tri.incident_minutes)} incident minutes` : ''}</li> : null}
              {tri.network_cause ? <li>Network cause: {tri.network_cause}</li> : null}
              {tri.device_model ? <li>Device {tri.device_model}{tri.device_effect != null ? ` (effect ${tri.device_effect} pts on ${tri.device_n} customers)` : ''}</li> : null}
              {tri.bss_fact ? <li>{tri.bss_fact}</li> : null}
              {tri.missing ? <li>Missing: {tri.missing}</li> : null}
            </ul>
            <div>Owner: <strong>{tri.owner || '—'}</strong> · Action: {tri.action}</div>
          </div>
        ) : <p className="nv-caption">Triage applies to measured customers below 65 only.</p>}
      </section>

      <section>
        <h3 className="nv-h3">Churn risk and priority</h3>
        <p className="mb-1">Churn probability <strong>{fmtShare(c.churn.p)}</strong> <span className="nv-caption">({c.churn.source === 'model' ? 'model' : 'empirical rate of similar customers'})</span></p>
        {c.churn.top_reasons ? <p className="nv-caption">Top reasons: {String(c.churn.top_reasons)}</p> : null}
        <p className="mb-1">Priority <strong>{fmtTnd(c.priority.tnd)}</strong> <span className="nv-caption">= {c.priority.rule}</span></p>
      </section>

      <section>
        <h3 className="nv-h3">Monthly history</h3>
        <div className="nv-table-wrap"><table className="table table-sm nv-table">
          <thead><tr><th>Month</th><th>Status</th><th className="text-end">Behaviour</th><th className="text-end">Revenue</th><th className="text-end">Top-ups</th><th className="text-end">Data (MB)</th></tr></thead>
          <tbody>{c.history.map((h) => <tr key={h.month}><td>{h.month}</td><td>{h.contract_status || '—'}</td><td className="text-end">{h.behaviour == null ? 'n.e.' : Math.round(h.behaviour)}</td>
            <td className="text-end">{fmtNum(h.revenue)}</td><td className="text-end">{fmtNum(h.recharge)}</td><td className="text-end">{fmtNum(h.data_usage)}</td></tr>)}</tbody>
        </table></div>
        <div className="nv-caption">QoE exists only inside the SmartCare window; monthly history shows behaviour.</div>
      </section>

      <section>
        <h3 className="nv-h3">Complaints ({c.complaints.length})</h3>
        {c.complaints.length ? <ul className="nv-bullets">{c.complaints.map((k, i) => <li key={i}>{String(k.day)} · {k.family || 'unclassified'}{k.typologie ? ` · ${k.typologie}` : ''} <span className="nv-caption">({k.label_source})</span></li>)}</ul> : <p className="nv-caption">No complaint on record.</p>}
      </section>

      <section>
        <h3 className="nv-h3">Sites used</h3>
        {c.cells.length ? <ul className="nv-bullets">{c.cells.map((x) => <li key={x.site_code}>{x.site_code} {x.ville || ''}: {Math.round(x.share * 100)} % of events, QoS {x.site_qos ?? 'n.e.'}</li>)}</ul> : <p className="nv-caption">No SmartCare events.</p>}
      </section>
    </div>
  )
}
