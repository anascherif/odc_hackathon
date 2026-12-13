// Priorities (task F7): ranked sites with the recommended fix, ranked customers, and the action workflow.
import { Fragment, useCallback, useEffect, useState } from 'react'
import ActionDialog from '../src/components/actions/ActionDialog'
import { ErrorAlert, Loading } from '../src/components/common/States'
import AppLayout from '../src/components/layout/AppLayout'
import { api, filterParams } from '../src/lib/api'
import { VERDICTS } from '../src/lib/colours'
import { fmtInt, fmtShare, fmtTnd } from '../src/lib/format'
import { useStore } from '../src/state/store'

const STATUS_LABEL = { to_validate: 'To validate', in_progress: 'In progress', done: 'Done', rejected: 'Rejected' }
const NEXT = { to_validate: ['in_progress', 'rejected'], in_progress: ['done', 'to_validate'], rejected: ['to_validate'], done: [] }

function SitesTable({ onAct }) {
  const { state } = useStore()
  const [sort, setSort] = useState('p')
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [open, setOpen] = useState(null)
  useEffect(() => {
    const ctl = new AbortController()
    setData(null); setError(null)
    api.get('/priorities/sites', { ...filterParams(state.filters), sort, limit: 25 }, { signal: ctl.signal }).then(setData).catch((e) => e.name !== 'AbortError' && setError(e))
    return () => ctl.abort()
  }, [state.filters, sort])
  if (error) return <ErrorAlert error={error} />
  if (!data) return <Loading lines={8} />
  return (
    <div>
      <div className="d-flex gap-2 align-items-center mb-1">
        <div className="btn-group btn-group-sm">
          <button type="button" className={`btn ${sort === 'p' ? 'btn-dark' : 'btn-outline-secondary'}`} onClick={() => setSort('p')}>Customers × gravity × recurrence</button>
          <button type="button" className={`btn ${sort === 'p_tnd' ? 'btn-dark' : 'btn-outline-secondary'}`} onClick={() => setSort('p_tnd')}>Dinars at stake</button>
        </div>
      </div>
      <div className="nv-caption mb-1">Rule: {sort === 'p' ? data.rule : data.rule_tnd}. {data.assumptions.note}</div>
      <div className="nv-table-wrap"><table className="table table-sm table-hover nv-table">
        <thead><tr><th>#</th><th>Site</th><th>Zone</th><th className="text-end">N</th><th className="text-end">G</th><th className="text-end">Rec</th><th className="text-end">P</th><th className="text-end">TND</th><th>Cause</th><th>Recommended fix</th><th /></tr></thead>
        <tbody>{data.rows.map((r) => (
          <Fragment key={r.site_code}>
            <tr onClick={() => setOpen(open === r.site_code ? null : r.site_code)} style={{ cursor: 'pointer' }}>
              <td>{r.rank}</td><td>{r.site_code}</td><td>{r.deleg_name}, {r.gov_name}</td><td className="text-end">{r.n}</td><td className="text-end">{r.g}</td>
              <td className="text-end">{r.rec}</td><td className="text-end">{r.p}</td><td className="text-end">{fmtTnd(r.p_tnd)}</td><td>{r.cause}</td>
              <td>{r.action.label}{r.action.capex ? <span className="nv-badge">capex</span> : null}</td>
              <td><button type="button" className="btn btn-sm btn-primary" onClick={(e) => { e.stopPropagation(); onAct({ type: 'site', id: r.site_code, title: `${r.action.label} on ${r.site_code} (${r.deleg_name})`, details: { action: r.action, n: r.n, p: r.p, p_tnd: r.p_tnd, cause: r.cause } }) }}>Create action</button></td>
            </tr>
            {open === r.site_code ? (
              <tr><td colSpan={11} className="nv-detail">
                <div><strong>Why this fix:</strong> {r.action.reasons.join('; ') || '—'}. Expected recovery {r.action.recovery_pct ?? '—'} % (reference engine), cost assumption {fmtTnd(r.action.cost_tnd)}.</div>
                <div className="nv-caption">KPIs (30 days): PRB {r.kpi.prb_load ?? '—'} %, user throughput {r.kpi.thr_kbps ?? '—'} kbps, CQI {r.kpi.cqi ?? '—'}, congested cells {r.kpi.congested_cells ?? 0} of {r.kpi.cells ?? '—'}. QoS {r.qos_30d ?? '—'}/100. Simulation, hypothesis: the digital twin needs the AI track's transfer model.</div>
              </td></tr>
            ) : null}
          </Fragment>
        ))}</tbody>
      </table></div>
    </div>
  )
}

function CustomersTable({ onAct }) {
  const { state } = useStore()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => {
    const ctl = new AbortController()
    setData(null); setError(null)
    api.get('/priorities/customers', { ...filterParams(state.filters), limit: 25 }, { signal: ctl.signal }).then(setData).catch((e) => e.name !== 'AbortError' && setError(e))
    return () => ctl.abort()
  }, [state.filters])
  if (error) return <ErrorAlert error={error} />
  if (!data) return <Loading lines={8} />
  return (
    <div>
      <div className="nv-caption mb-1">Rule: {data.rule}. {data.note}</div>
      <div className="nv-table-wrap"><table className="table table-sm nv-table">
        <thead><tr><th>#</th><th>Customer</th><th>Offer</th><th className="text-end">Value/month</th><th className="text-end">Churn</th><th className="text-end">QoE</th><th className="text-end">Gravity</th><th className="text-end">Priority</th><th>Verdict</th><th>Action</th><th /></tr></thead>
        <tbody>{data.rows.map((r) => (
          <tr key={r.customer_ref}><td>{r.rank}</td><td><a href={`/customers?ref=${r.customer_ref}`}>{r.customer_ref}</a></td><td>{r.offer_name}</td><td className="text-end">{fmtTnd(r.value_month)}</td>
            <td className="text-end">{fmtShare(r.churn_p)}</td><td className="text-end">{r.qoe == null ? 'n.e.' : Math.round(r.qoe)}</td><td className="text-end">{r.gravity}</td>
            <td className="text-end">{fmtTnd(r.priority_tnd)}</td><td>{r.verdict ? VERDICTS[r.verdict]?.label : '—'}</td><td>{r.action}</td>
            <td><button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => onAct({ type: 'customer', id: r.customer_ref, title: `${r.action} for ${r.customer_ref}`, kind: r.verdict === 'device' ? 'device_offer' : 'retention', details: { priority_tnd: r.priority_tnd, verdict: r.verdict } })}>Create action</button></td></tr>
        ))}</tbody>
      </table></div>
    </div>
  )
}

function ActionPlan({ refresh }) {
  const [rows, setRows] = useState(null)
  const [error, setError] = useState(null)
  const load = useCallback(() => api.get('/actions').then((d) => setRows(d.rows)).catch(setError), [])
  useEffect(() => { load() }, [load, refresh])
  const move = async (id, status) => { try { await api.patch(`/actions/${id}`, { status }); load() } catch (e) { setError(e) } }
  if (error) return <ErrorAlert error={error} onRetry={load} />
  if (!rows) return <Loading lines={3} />
  if (!rows.length) return <p className="nv-empty">No action yet. Create one from a site or a customer above; it starts "to validate".</p>
  return (
    <table className="table table-sm nv-table">
      <thead><tr><th>#</th><th>Created</th><th>Title</th><th>Owner</th><th>Status</th><th>Move to</th></tr></thead>
      <tbody>{rows.map((a) => (
        <tr key={a.id}><td>{a.id}</td><td>{String(a.created_at).slice(0, 16).replace('T', ' ')}</td><td>{a.title}</td><td>{a.owner || '—'}</td><td>{STATUS_LABEL[a.status]}</td>
          <td className="d-flex gap-1">{NEXT[a.status].map((s) => <button key={s} type="button" className="btn btn-sm btn-outline-secondary" onClick={() => move(a.id, s)}>{STATUS_LABEL[s]}</button>)}</td></tr>
      ))}</tbody>
    </table>
  )
}

export default function PrioritiesPage() {
  const [tab, setTab] = useState('sites')
  const [target, setTarget] = useState(null)
  const [refresh, setRefresh] = useState(0)
  return (
    <AppLayout title="Priorities" breadcrumb={false}>
      <h1 className="nv-page-title">Fix first</h1>
      <ul className="nav nav-tabs mb-2">
        {[['sites', 'Sites'], ['customers', 'Customers'], ['plan', 'Action plan']].map(([k, l]) => (
          <li className="nav-item" key={k}><button type="button" className={`nav-link${tab === k ? ' active' : ''}`} onClick={() => setTab(k)}>{l}</button></li>
        ))}
      </ul>
      {tab === 'sites' ? <SitesTable onAct={setTarget} /> : null}
      {tab === 'customers' ? <CustomersTable onAct={setTarget} /> : null}
      {tab === 'plan' ? <ActionPlan refresh={refresh} /> : null}
      {target ? <ActionDialog kind="action" target={target} onClose={() => setTarget(null)} onDone={() => setRefresh((x) => x + 1)} /> : null}
    </AppLayout>
  )
}
