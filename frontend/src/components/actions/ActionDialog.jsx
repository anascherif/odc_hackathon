// Two-step dialog (task F5, F7): preview → confirm. Used for "Create action" and "Export".
import { useEffect, useState } from 'react'
import { api } from '../../lib/api'
import { useStore } from '../../state/store'

const OWNERS = { network_fix: 'Radio team', retention: 'Customer care', device_offer: 'Commercial', care_callback: 'Customer care', other: '' }

function download(blob, name) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = name; a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export async function confirmExport(token) {
  const res = await fetch('/api/exports/confirm', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token }) })
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || `Export failed (${res.status})`)
  const name = (res.headers.get('Content-Disposition') || '').match(/filename="(.+)"/)?.[1] || 'export.csv'
  download(await res.blob(), name)
  return Number(res.headers.get('X-Export-Rows') || 0)
}

// kind: 'action' | 'export'. zone: a zone panel payload; or target: {type, id, title}; or exportFilters for lists.
export default function ActionDialog({ kind, zone, target, exportFilters, sort = 'priority', onClose, onDone }) {
  const { state } = useStore()
  const defaultTarget = target || (zone ? { type: zone.level === 'site' ? 'site' : 'zone', id: zone.zone_id, title: zone.zone_name } : null)
  const [form, setForm] = useState({ kind: target?.kind || (zone?.level === 'site' || target?.type === 'site' ? 'network_fix' : 'retention'), title: defaultTarget ? `Act on ${defaultTarget.title}` : '', owner: '' })
  const [preview, setPreview] = useState(null)
  const [error, setError] = useState(null)
  const [done, setDone] = useState(null)
  const [busy, setBusy] = useState(false)

  const filters = exportFilters || (() => {
    const f = { ...state.filters, period_type: state.filters.periodType }
    if (zone?.level === 'site') f.site = zone.zone_id
    if (zone?.level === 'delegation') f.deleg = zone.zone_id
    if (zone?.level === 'governorate') f.gov = zone.zone_id
    return f
  })()

  useEffect(() => { setForm((f) => ({ ...f, owner: f.owner || OWNERS[f.kind] })) }, [form.kind])

  const doPreview = async () => {
    setBusy(true); setError(null)
    try {
      if (kind === 'export') setPreview(await api.post('/exports/preview', { kind: 'customers', filters: { ...filters, below_65: filters.below_65 ?? true }, sort }))
      else setPreview(await api.post('/actions/preview', { kind: form.kind, target_type: defaultTarget.type, target_id: defaultTarget.id, title: form.title, owner: form.owner, details: { zone_summary: zone ? { share_below_65: zone.share_below_65, customers_impacted: zone.customers_impacted, probable_cause: zone.probable_cause } : target?.details || {} } }))
    } catch (e) { setError(e) } finally { setBusy(false) }
  }
  const doConfirm = async () => {
    setBusy(true); setError(null)
    try {
      if (kind === 'export') setDone(`${(await confirmExport(preview.token)).toLocaleString()} rows downloaded.`)
      else { const a = await api.post('/actions/confirm', { token: preview.token }); setDone(`Action #${a.id} created, status "to validate".`) }
      onDone?.()
    } catch (e) { setError(e) } finally { setBusy(false) }
  }

  useEffect(() => { if (kind === 'export') doPreview() }, []) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="nv-modal-backdrop" role="dialog" aria-modal="true" aria-label={kind === 'export' ? 'Export customers' : 'Create action'}>
      <div className="nv-modal">
        <div className="d-flex justify-content-between"><h2 className="h5">{kind === 'export' ? 'Export customers' : 'Create action'}</h2>
          <button type="button" className="btn-close" aria-label="Close" onClick={onClose} /></div>
        {error ? <div className="alert alert-danger py-2">{error.message}</div> : null}
        {done ? <div className="alert alert-success py-2">{done}</div> : null}
        {kind === 'action' && !preview ? (
          <div className="vstack gap-2">
            <label className="form-label nv-caption mb-0">Type</label>
            <select className="form-select form-select-sm" value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value, owner: OWNERS[e.target.value] })}>
              {Object.keys(OWNERS).map((k) => <option key={k} value={k}>{k.replaceAll('_', ' ')}</option>)}
            </select>
            <label className="form-label nv-caption mb-0">Title</label>
            <input className="form-control form-control-sm" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
            <label className="form-label nv-caption mb-0">Owner</label>
            <input className="form-control form-control-sm" value={form.owner} onChange={(e) => setForm({ ...form, owner: e.target.value })} />
            <button type="button" className="btn btn-sm btn-outline-secondary align-self-start" disabled={busy || !form.title} onClick={doPreview}>Preview</button>
          </div>
        ) : null}
        {preview && !done ? (
          <div>
            {kind === 'export' ? (
              <>
                <p><strong>{preview.summary.rows.toLocaleString()}</strong> customers will be exported{preview.summary.total_matching > preview.summary.rows ? ` (of ${preview.summary.total_matching.toLocaleString()} matching, capped)` : ''}.</p>
                <p className="nv-caption">{preview.summary.note}</p>
                <div className="nv-table-wrap"><table className="table table-sm nv-table"><thead><tr>{preview.summary.columns.slice(0, 7).map((c) => <th key={c}>{c}</th>)}</tr></thead>
                  <tbody>{preview.summary.sample.map((r) => <tr key={r.customer_ref}>{preview.summary.columns.slice(0, 7).map((c) => <td key={c}>{String(r[c] ?? '')}</td>)}</tr>)}</tbody></table></div>
              </>
            ) : (
              <ul className="nv-bullets"><li>{preview.summary.title}</li><li>Target: {preview.summary.target}</li><li>Owner: {preview.summary.owner || '—'}</li><li>Status after approval: to validate</li></ul>
            )}
            <div className="d-flex gap-2">
              <button type="button" className="btn btn-sm btn-primary" disabled={busy} onClick={doConfirm}>Approve</button>
              <button type="button" className="btn btn-sm btn-outline-secondary" onClick={onClose}>Cancel</button>
            </div>
            <div className="nv-caption mt-1">Nothing is written before Approve. The approval is logged in the audit trail.</div>
          </div>
        ) : null}
      </div>
    </div>
  )
}
