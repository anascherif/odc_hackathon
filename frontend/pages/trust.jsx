// Trust screen (task F9): health, data quality, formulas and thresholds, model cards, drift, audit.
import { useCallback, useEffect, useState } from 'react'
import { ErrorAlert, Loading } from '../src/components/common/States'
import AppLayout from '../src/components/layout/AppLayout'
import { api } from '../src/lib/api'
import { fmtInt } from '../src/lib/format'

function useGet(path, params) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const load = useCallback(() => { setError(null); api.get(path, params).then(setData).catch(setError) }, [path]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { load() }, [load])
  return { data, error, load }
}

function Counts({ title, rows, keyName }) {
  if (!rows?.length) return null
  const total = rows.reduce((a, b) => a + b.n, 0)
  return (
    <div className="col-md-4">
      <h3 className="nv-h3">{title}</h3>
      <table className="table table-sm nv-table"><tbody>{rows.map((r, i) => (
        <tr key={i}><td>{keyName.map((k) => r[k]).join(' · ')}</td><td className="text-end">{fmtInt(r.n)}</td><td className="text-end nv-caption">{Math.round((100 * r.n) / total)} %</td></tr>
      ))}</tbody></table>
    </div>
  )
}

function Health() {
  const { data: h, error, load } = useGet('/health', { refresh: true })
  if (error) return <ErrorAlert error={error} onRetry={load} />
  if (!h) return <Loading />
  return (
    <>
      <p>Status <strong>{h.status}</strong> · data mode <strong>{h.data_mode}</strong> · database <strong>{h.database.reachable ? 'reachable' : `unreachable (${h.database.note})`}</strong> · LLM <strong>{h.llm.configured ? h.llm.provider : 'not configured'}</strong></p>
      {h.missing_tables.length ? <div className="alert alert-warning">Tables not available yet: {h.missing_tables.join(', ')}</div> : null}
      <details><summary>Tables served ({h.tables.length})</summary>
        <table className="table table-sm nv-table"><thead><tr><th>Table</th><th className="text-end">Rows</th><th>Updated (UTC)</th><th>Used by</th></tr></thead>
          <tbody>{h.tables.map((t) => <tr key={t.name}><td><code>{t.name}</code></td><td className="text-end">{fmtInt(t.rows)}</td><td>{t.updated_at}</td><td>{t.used_by || '—'}</td></tr>)}</tbody></table>
      </details>
    </>
  )
}

function Quality() {
  const { data: q, error } = useGet('/quality')
  if (error) return <ErrorAlert error={error} />
  if (!q) return <Loading lines={4} />
  return (
    <>
      <div className="row">
        <Counts title="Score state" rows={q.score_states} keyName={['product', 'state']} />
        <Counts title="QoS source" rows={q.qos_source} keyName={['source']} />
        <Counts title="Zone attachment" rows={q.site_source} keyName={['source']} />
        <Counts title="Churn source" rows={q.churn_source} keyName={['source']} />
        <Counts title="Latency source" rows={q.latency_source} keyName={['source']} />
        <Counts title="Site → delegation match" rows={q.site_geo_match} keyName={['method']} />
        <Counts title="Complaint family source" rows={q.complaint_labels} keyName={['label_source']} />
      </div>
      {q.customer_cells?.length ? <p className="nv-caption">Customers with SmartCare cells: {fmtInt(q.customer_cells[0].customers_with_cells)}, of which in BSS {fmtInt(q.customer_cells[0].in_bss)}; most-used site differs from the BSS home site for {Math.round(100 * q.customer_cells[0].top_site_differs_from_home)} %.</p> : null}
      <h3 className="nv-h3">Known limits</h3>
      <ul className="nv-bullets">{q.known_limits.map((l) => <li key={l}>{l}</li>)}</ul>
    </>
  )
}

function Formulas() {
  const { data, error } = useGet('/formulas')
  if (error) return <ErrorAlert error={error} />
  if (!data) return <Loading lines={4} />
  const kpis = data.thresholds?.qos?.kpis || {}
  const cal = data.calibrated?.qos?.kpis || {}
  return (
    <>
      <table className="table table-sm nv-table"><thead><tr><th>Ref</th><th>Name</th><th>Formula</th><th>Note</th></tr></thead>
        <tbody>{data.formulas.map((f) => <tr key={f.id}><td>{f.id}</td><td>{f.name}</td><td><code>{f.formula}</code></td><td className="nv-caption">{f.note}</td></tr>)}</tbody></table>
      <h3 className="nv-h3">QoS thresholds (good / bad)</h3>
      <table className="table table-sm nv-table"><thead><tr><th>KPI</th><th>Family</th><th className="text-end">Team</th><th className="text-end">Calibrated</th><th>Source</th></tr></thead>
        <tbody>{Object.entries(kpis).map(([k, v]) => <tr key={k}><td>{k}</td><td>{v.family}</td><td className="text-end">{v.good} / {v.bad}</td>
          <td className="text-end">{cal[k] ? `${cal[k].good ?? v.good} / ${cal[k].bad ?? v.bad}` : '—'}</td><td>{cal[k] ? <span className="nv-badge">calibrated</span> : <span className="nv-badge">team threshold</span>}</td></tr>)}</tbody></table>
      <p className="nv-caption">{data.note}</p>
    </>
  )
}

function Models() {
  const { data, error } = useGet('/models')
  const { data: drift } = useGet('/drift')
  if (error) return <ErrorAlert error={error} />
  if (!data) return <Loading lines={3} />
  return (
    <>
      {data.cards.length ? data.cards.map((c, i) => <pre key={i} className="nv-sql">{JSON.stringify(c, null, 2)}</pre>) : <p className="nv-caption">{data.note}</p>}
      <h3 className="nv-h3">Drift</h3>
      {!drift ? <Loading lines={2} /> : (
        <>
          <table className="table table-sm nv-table"><thead><tr><th>Product</th><th>Metric</th><th>Month</th><th className="text-end">Value</th><th className="text-end">Previous</th><th className="text-end">z</th><th>Status</th></tr></thead>
            <tbody>{drift.checks.map((c, i) => <tr key={i}><td>{c.product}</td><td>{c.metric}</td><td>{c.month}</td><td className="text-end">{c.value}</td><td className="text-end">{c.previous}</td><td className="text-end">{c.z}</td>
              <td><span className={`nv-badge${c.status === 'alert' ? ' text-danger' : ''}`}>{c.status}</span></td></tr>)}</tbody></table>
          <p className="nv-caption">{drift.rule}. {drift.prediction_note}</p>
        </>
      )}
    </>
  )
}

function Audit() {
  const { data, error, load } = useGet('/audit', { limit: 50 })
  if (error) return <ErrorAlert error={error} onRetry={load} />
  if (!data) return <Loading lines={3} />
  if (!data.rows.length) return <p className="nv-empty">No confirmed action yet.</p>
  return (
    <table className="table table-sm nv-table"><thead><tr><th>At (UTC)</th><th>Actor</th><th>Event</th><th>Detail</th></tr></thead>
      <tbody>{data.rows.map((r, i) => <tr key={i}><td>{r.at.slice(0, 19).replace('T', ' ')}</td><td>{r.actor}</td><td>{r.event}</td><td className="nv-caption">{JSON.stringify({ ...r, at: undefined, actor: undefined, event: undefined })}</td></tr>)}</tbody></table>
  )
}

const TABS = [['quality', 'Data quality', Quality], ['formulas', 'Formulas and thresholds', Formulas], ['models', 'Models and drift', Models], ['audit', 'Audit log', Audit]]

export default function Trust() {
  const [tab, setTab] = useState('quality')
  const Body = TABS.find((t) => t[0] === tab)[2]
  return (
    <AppLayout title="Trust" breadcrumb={false}>
      <h1 className="nv-page-title">Trust</h1>
      <Health />
      <ul className="nav nav-tabs my-2">{TABS.map(([k, l]) => <li className="nav-item" key={k}><button type="button" className={`nav-link${tab === k ? ' active' : ''}`} onClick={() => setTab(k)}>{l}</button></li>)}</ul>
      <Body />
    </AppLayout>
  )
}
