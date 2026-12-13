// A figure that opens its proof card (task F9): formula, SQL, filters, tables, row count.
import { useState } from 'react'
import { api, filterParams } from '../../lib/api'
import { useStore } from '../../state/store'

export default function ProofLink({ metric, level, zoneId, children }) {
  const { state } = useStore()
  const [open, setOpen] = useState(false)
  const [proof, setProof] = useState(null)
  const [error, setError] = useState(null)

  const toggle = async () => {
    const next = !open
    setOpen(next)
    if (next && !proof) {
      try {
        setProof(await api.get('/proof', { metric, level, zone_id: zoneId, ...filterParams(state.filters) }))
      } catch (e) { setError(e) }
    }
  }
  return (
    <span className="nv-proof">
      <button type="button" className="nv-proof-link" onClick={toggle} aria-expanded={open} title="Show how this figure is computed">{children}</button>
      {open ? (
        <div className="nv-proof-card" role="dialog" aria-label={`Proof of ${metric}`}>
          <button type="button" className="btn-close float-end" aria-label="Close" onClick={() => setOpen(false)} />
          <div className="nv-proof-title">{metric.replaceAll('_', ' ')}</div>
          {error ? <div className="text-danger">{error.message}</div> : !proof ? <div className="nv-caption">Loading…</div> : (
            <>
              <div><strong>{typeof proof.value === 'number' ? Math.round(proof.value * 10000) / 10000 : String(proof.value)}</strong> · formula {proof.formula}: {proof.formula_text}</div>
              <div className="nv-caption">Rows scanned: {proof.rows_scanned?.toLocaleString()} · filters: {Object.keys(proof.filters).length ? JSON.stringify(proof.filters) : 'none'}</div>
              <div className="nv-caption">Tables: {proof.tables.map((t) => `${t.name} (${t.rows.toLocaleString()} rows, ${t.updated_at.slice(0, 16)})`).join('; ')}</div>
              <details><summary className="nv-caption">SQL</summary><pre className="nv-sql">{proof.sql}</pre></details>
            </>
          )}
        </div>
      ) : null}
    </span>
  )
}
