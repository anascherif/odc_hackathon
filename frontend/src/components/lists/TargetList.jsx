// Filtered, ranked customer list with export (task F5).
import { useEffect, useState } from 'react'
import { api, filterParams } from '../../lib/api'
import { VERDICTS } from '../../lib/colours'
import { fmtInt, fmtShare, fmtTnd } from '../../lib/format'
import { useStore } from '../../state/store'
import ActionDialog from '../actions/ActionDialog'
import { ErrorAlert, Loading } from '../common/States'
import { ScoreChip } from '../panels/CustomerCard'

export const READY_LISTS = [
  { id: 'priority', label: 'Highest stake below 65', params: { below_65: true, sort: 'priority' } },
  { id: 'silent', label: 'Silent sufferers', params: { below_65: true, silent: true, sort: 'priority' } },
  { id: 'network', label: 'Network verdict', params: { verdict: 'network', sort: 'priority' } },
  { id: 'device', label: 'Device verdict', params: { verdict: 'device', sort: 'priority' } },
  { id: 'customer_side', label: 'Customer-side verdict', params: { verdict: 'customer_side', sort: 'priority' } },
  { id: 'churn', label: 'Highest churn risk', params: { sort: 'churn' } },
]
const PAGE = 50

export default function TargetList({ extra = {}, onOpen }) {
  const { state } = useStore()
  const [list, setList] = useState(READY_LISTS[0].id)
  const [page, setPage] = useState(0)
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [exporting, setExporting] = useState(false)
  const params = { ...READY_LISTS.find((l) => l.id === list).params, ...extra }

  useEffect(() => { setPage(0) }, [list, state.filters, JSON.stringify(extra)]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const ctl = new AbortController()
    setData(null); setError(null)
    api.get('/customers', { ...filterParams(state.filters), ...params, limit: PAGE, offset: page * PAGE }, { signal: ctl.signal })
      .then(setData).catch((e) => e.name !== 'AbortError' && setError(e))
    return () => ctl.abort()
  }, [list, page, state.filters, JSON.stringify(extra)]) // eslint-disable-line react-hooks/exhaustive-deps

  const { sort, ...rest } = params
  return (
    <div>
      <div className="d-flex flex-wrap gap-1 mb-2">
        {READY_LISTS.map((l) => <button key={l.id} type="button" className={`btn btn-sm ${list === l.id ? 'btn-dark' : 'btn-outline-secondary'}`} onClick={() => setList(l.id)}>{l.label}</button>)}
        <button type="button" className="btn btn-sm btn-outline-secondary ms-auto" onClick={() => setExporting(true)} disabled={!data?.total}>Export</button>
      </div>
      {Object.keys(extra).length ? <div className="nv-caption mb-1">Scope: {Object.entries(extra).map(([k, v]) => `${k} ${v}`).join(', ')}</div> : null}
      {error ? <ErrorAlert error={error} /> : !data ? <Loading lines={8} /> : (
        <>
          <div className="nv-caption mb-1">{fmtInt(data.total)} customers. {data.rule ? `Rule: ${data.rule}.` : `Sorted by ${data.sort}.`}</div>
          <div className="nv-table-wrap"><table className="table table-sm table-hover nv-table">
            <thead><tr><th>Reference</th><th>Product</th><th>Offer</th><th>Score</th><th className="text-end">QoE</th><th className="text-end">Churn</th><th className="text-end">Priority</th><th>Verdict</th><th>Zone</th></tr></thead>
            <tbody>{data.rows.map((r) => (
              <tr key={r.customer_ref} onClick={() => onOpen?.(r.customer_ref)} style={{ cursor: 'pointer' }}>
                <td>{r.customer_ref}</td><td>{r.product}</td><td>{r.offer_name}</td><td><ScoreChip score={r.global} state={r.state} /></td>
                <td className="text-end">{r.qoe == null ? 'n.e.' : Math.round(r.qoe)}</td><td className="text-end">{fmtShare(r.churn_p)}</td>
                <td className="text-end">{fmtTnd(r.priority_tnd)}</td><td>{r.verdict ? VERDICTS[r.verdict]?.label : '—'}</td><td>{r.deleg_name || '—'}</td>
              </tr>
            ))}</tbody>
          </table></div>
          <div className="d-flex gap-2 align-items-center">
            <button type="button" className="btn btn-sm btn-outline-secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
            <span className="nv-caption">Page {page + 1} of {Math.max(1, Math.ceil(data.total / PAGE))}</span>
            <button type="button" className="btn btn-sm btn-outline-secondary" disabled={(page + 1) * PAGE >= data.total} onClick={() => setPage(page + 1)}>Next</button>
          </div>
        </>
      )}
      {exporting ? <ActionDialog kind="export" exportFilters={{ ...state.filters, period_type: state.filters.periodType, below_65: false, ...rest }} sort={sort} onClose={() => setExporting(false)} /> : null}
    </div>
  )
}
