// Irritants and impacts (task F8): complaints, silent sufferers, "the customer was right", bad starts.
import { useRouter } from 'next/router'
import { useEffect, useState } from 'react'
import { ErrorAlert, Loading } from '../src/components/common/States'
import AppLayout from '../src/components/layout/AppLayout'
import { api, filterParams } from '../src/lib/api'
import { SERIES } from '../src/lib/colours'
import { fmtInt, fmtShare, fmtTnd } from '../src/lib/format'
import { useStore } from '../src/state/store'

function useInsight(name, extra = {}) {
  const { state } = useStore()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => {
    const ctl = new AbortController()
    setData(null); setError(null)
    api.get(`/insights/${name}`, { ...filterParams(state.filters), ...extra }, { signal: ctl.signal }).then(setData).catch((e) => e.name !== 'AbortError' && setError(e))
    return () => ctl.abort()
  }, [name, state.filters]) // eslint-disable-line react-hooks/exhaustive-deps
  return { data, error }
}

function Block({ title, figure, caption, children }) {
  const [open, setOpen] = useState(false)
  return (
    <section className="nv-block">
      <div className="d-flex justify-content-between align-items-start">
        <div><h2 className="nv-h3 mb-0">{title}</h2><div className="nv-block-figure">{figure}</div><div className="nv-caption">{caption}</div></div>
        {children ? <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => setOpen(!open)} aria-expanded={open}>{open ? 'Hide list' : 'Open list'}</button> : null}
      </div>
      {open ? <div className="mt-2">{children}</div> : null}
    </section>
  )
}

function CustomerRows({ rows, cols }) {
  const router = useRouter()
  return (
    <div className="nv-table-wrap"><table className="table table-sm table-hover nv-table">
      <thead><tr>{cols.map(([k, l]) => <th key={k}>{l}</th>)}</tr></thead>
      <tbody>{rows.map((r) => <tr key={r.customer_ref} style={{ cursor: 'pointer' }} onClick={() => router.push({ pathname: '/customers', query: { ref: r.customer_ref } })}>
        {cols.map(([k, , f]) => <td key={k}>{f ? f(r[k]) : r[k] ?? '—'}</td>)}</tr>)}</tbody>
    </table></div>
  )
}

function Complaints() {
  const { data, error } = useInsight('complaints')
  if (error) return <ErrorAlert error={error} />
  if (!data) return <Loading lines={3} />
  const months = [...new Set(data.by_month_family.map((r) => r.month))].sort()
  const fams = [...new Set(data.by_month_family.map((r) => r.family))]
  const total = (m) => data.by_month_family.filter((r) => r.month === m).reduce((a, b) => a + b.n, 0)
  const max = Math.max(1, ...months.map(total))
  return (
    <Block title="Complaints by family" figure={fmtInt(data.by_month_family.reduce((a, b) => a + b.n, 0))} caption={data.note}>
      <div className="nv-bars">
        {months.map((m) => (
          <div key={m} className="nv-bar-col" title={m}>
            <div className="nv-bar-stack" style={{ height: `${(100 * total(m)) / max}%` }}>
              {fams.map((f, i) => { const n = data.by_month_family.find((r) => r.month === m && r.family === f)?.n || 0
                return <div key={f} style={{ flex: n, background: SERIES[i % SERIES.length] }} title={`${f}: ${n}`} /> })}
            </div><div className="nv-caption">{m.slice(5)}</div>
          </div>
        ))}
      </div>
      <div className="d-flex gap-3 flex-wrap">{fams.map((f, i) => <span key={f}><span className="nv-swatch" style={{ background: SERIES[i % SERIES.length] }} />{f}</span>)}</div>
      <div className="nv-caption">Label sources: {data.label_sources.map((l) => `${l.label_source} ${fmtInt(l.n)}`).join(' · ')}</div>
    </Block>
  )
}

function Silent() {
  const { data, error } = useInsight('silent-sufferers', { limit: 100 })
  if (error) return <ErrorAlert error={error} />
  if (!data) return <Loading lines={3} />
  return (
    <Block title="Silent sufferers" figure={fmtInt(data.count)} caption={`${data.headline} Rule: ${data.rule}.`}>
      <div className="nv-caption mb-1">By governorate: {data.by_governorate.slice(0, 8).map((g) => `${g.zone_name} ${g.n}`).join(' · ')}</div>
      <CustomerRows rows={data.rows} cols={[['customer_ref', 'Customer'], ['product', 'Product'], ['offer_name', 'Offer'], ['qoe', 'QoE', (v) => (v == null ? 'n.e.' : Math.round(v))], ['churn_p', 'Churn', fmtShare], ['priority_tnd', 'Priority', fmtTnd], ['verdict', 'Verdict'], ['deleg_name', 'Delegation']]} />
    </Block>
  )
}

function CustomerWasRight() {
  const { data, error } = useInsight('customer-was-right')
  if (error) return <ErrorAlert error={error} />
  if (!data) return <Loading lines={3} />
  const t = data.totals
  return (
    <Block title="The customer was right" figure={fmtShare(data.confirmed_share)} caption={`of measurable technical complaints are confirmed by the measurement: ${fmtInt(t.confirmed)} confirmed, ${fmtInt(t.not_confirmed)} not confirmed, ${fmtInt(t.not_measurable)} not measurable. Rule: ${data.rule}.`}>
      <table className="table table-sm nv-table"><thead><tr><th>Month</th><th>Label</th><th className="text-end">Complaints</th></tr></thead>
        <tbody>{data.by_month.map((r) => <tr key={`${r.month}-${r.label}`}><td>{r.month}</td><td>{r.label.replaceAll('_', ' ')}</td><td className="text-end">{fmtInt(r.n)}</td></tr>)}</tbody></table>
    </Block>
  )
}

function BadStarts() {
  const { data, error } = useInsight('bad-starts', { limit: 100 })
  if (error) return <ErrorAlert error={error} />
  if (!data) return <Loading lines={3} />
  return (
    <Block title="Bad starts" figure={fmtInt(data.count)} caption={`of ${fmtInt(data.new_customers)} new customers. Reasons: ${Object.entries(data.reasons).map(([k, v]) => `${k} ${v}`).join(' · ') || '—'}. Rule: ${data.rule}.`}>
      <CustomerRows rows={data.rows} cols={[['customer_ref', 'Customer'], ['offer_name', 'Offer'], ['life_time', 'Months'], ['behaviour', 'Behaviour', (v) => (v == null ? 'n.e.' : Math.round(v))], ['ref_behaviour', 'Peers'], ['gap', 'Gap'], ['reason', 'Reason'], ['deleg_name', 'Delegation']]} />
    </Block>
  )
}

export default function IrritantsPage() {
  return (
    <AppLayout title="Irritants and impacts" breadcrumb={false}>
      <h1 className="nv-page-title">Irritants and impacts</h1>
      <div className="vstack gap-3">
        <Silent />
        <CustomerWasRight />
        <Complaints />
        <BadStarts />
        <section className="nv-block"><h2 className="nv-h3">Trajectory profiles</h2><p className="nv-caption mb-0">Profiles come from the AI track's clustering (M-track); shown here when published.</p></section>
      </div>
    </AppLayout>
  )
}
