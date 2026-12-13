// Two zones side by side (task F11).
import { useEffect, useState } from 'react'
import { api, filterParams } from '../../lib/api'
import { useStore } from '../../state/store'
import { ErrorAlert, Loading } from '../common/States'

const LABELS = {
  customers_evaluated: 'Customers evaluated', customers_impacted: 'Customers below 65', share_below_65: 'Share below 65',
  mean_score: 'Mean score', coverage: 'Coverage', churn_expected: 'Expected churners', mean_qoe: 'Mean QoE', mean_qos: 'Mean QoS', mean_behaviour: 'Mean behaviour',
}
const fmt = (k, v) => (v == null ? 'n.e.' : ['share_below_65', 'coverage'].includes(k) ? `${Math.round(v * 1000) / 10} %` : Number(v).toLocaleString())

export default function ComparePanel() {
  const { state } = useStore()
  const govs = state.meta?.governorates || []
  const [a, setA] = useState(govs[0]?.id || '')
  const [b, setB] = useState(govs[1]?.id || '')
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!a || !b) return
    const ctl = new AbortController()
    setData(null); setError(null)
    api.get('/compare', { a: `governorate:${a}`, b: `governorate:${b}`, ...filterParams(state.filters) }, { signal: ctl.signal })
      .then(setData).catch((e) => e.name !== 'AbortError' && setError(e))
    return () => ctl.abort()
  }, [a, b, state.filters])

  return (
    <div>
      <div className="d-flex gap-3 mb-3">
        {[[a, setA, 'Zone A'], [b, setB, 'Zone B']].map(([v, set, label]) => (
          <div key={label}><label className="form-label nv-caption">{label}</label>
            <select className="form-select form-select-sm" value={v} onChange={(e) => set(e.target.value)}>
              {govs.map((g) => <option key={g.id} value={g.id}>{g.label}</option>)}
            </select></div>
        ))}
      </div>
      {error ? <ErrorAlert error={error} /> : !data ? <Loading lines={6} /> : (
        <>
          <table className="table table-sm nv-table">
            <thead><tr><th /><th className="text-end">{data.a.name}</th><th className="text-end">{data.b.name}</th><th className="text-end">A − B</th></tr></thead>
            <tbody>{data.rows.map((r) => (
              <tr key={r.metric}><td>{LABELS[r.metric] || r.metric}</td><td className="text-end">{fmt(r.metric, r.a)}</td><td className="text-end">{fmt(r.metric, r.b)}</td>
                <td className="text-end">{r.delta == null ? '—' : fmt(r.metric, r.delta)}</td></tr>
            ))}</tbody>
          </table>
          <div className="row">
            {[data.a, data.b].map((z) => (
              <div className="col" key={z.id}><h3 className="nv-h3">Why critical · {z.name}</h3><ul className="nv-bullets">{z.why_critical.map((w, i) => <li key={i}>{w}</li>)}</ul></div>
            ))}
          </div>
        </>
      )}
    </div>
  )
}
