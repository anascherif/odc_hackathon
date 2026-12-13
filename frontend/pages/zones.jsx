// Zones and segments (tasks F2, F3, F11): map with drill-down, layers, side panel, compare, quadrant.
import { useCallback, useEffect, useState } from 'react'
import { ErrorAlert, Loading } from '../src/components/common/States'
import AppLayout from '../src/components/layout/AppLayout'
import { LAYERS, legendOf } from '../src/components/map/layers'
import TunisiaMap from '../src/components/map/TunisiaMap'
import ActionDialog from '../src/components/actions/ActionDialog'
import ComparePanel from '../src/components/panels/ComparePanel'
import ZonePanel, { BucketChip } from '../src/components/panels/ZonePanel'
import Quadrant from '../src/components/charts/Quadrant'
import { api, filterParams } from '../src/lib/api'
import { fmtInt, fmtShare } from '../src/lib/format'
import { useStore } from '../src/state/store'

const CHILD = { national: 'governorate', governorate: 'delegation', delegation: 'site', site: 'site' }

function Legend({ layer }) {
  const [open, setOpen] = useState(true)
  return (
    <div className="nv-legend">
      <button type="button" className="btn btn-sm btn-link p-0" onClick={() => setOpen(!open)} aria-expanded={open}>Legend</button>
      {open ? <ul>{legendOf(layer).map((l) => <li key={l.label}><span className="nv-swatch" style={{ background: l.colour }} />{l.label}</li>)}</ul> : null}
    </div>
  )
}

function LayerSwitch({ layer, onChange }) {
  return (
    <div className="nv-layers" role="radiogroup" aria-label="Map layer">
      {LAYERS.map((l) => (
        <label key={l.id} title={l.help}>
          <input type="radio" name="layer" value={l.id} checked={layer === l.id} onChange={() => onChange(l.id)} /> {l.label}
        </label>
      ))}
    </div>
  )
}

export default function ZonesPage() {
  const { state, actions } = useStore()
  const { scope, layer, filters, selection } = state
  const current = scope[scope.length - 1]
  const childLevel = CHILD[current.level]
  const parent = current.level === 'national' ? null : current.id
  const [rows, setRows] = useState(null)
  const [error, setError] = useState(null)
  const [tab, setTab] = useState('map')
  const [dialog, setDialog] = useState(null)

  useEffect(() => {
    const ctl = new AbortController()
    setRows(null); setError(null)
    const level = current.level === 'site' ? 'site' : childLevel
    api.get('/zones', { level, parent: level === 'governorate' ? null : level === 'site' ? scope.find((x) => x.level === 'delegation')?.id || null : parent, layer, ...filterParams(filters) }, { signal: ctl.signal })
      .then((d) => setRows(d.zones)).catch((e) => e.name !== 'AbortError' && setError(e))
    return () => ctl.abort()
  }, [current.level, current.id, childLevel, parent, layer, filters, scope])

  const onSelect = useCallback((z) => {
    if (z.level === 'site') actions.drill({ level: 'site', id: z.id, name: z.name })
    else actions.drill({ level: z.level, id: z.id, name: z.name })
  }, [actions])

  const panelLevel = selection?.type === 'site' ? 'site' : selection?.level || 'national'
  const panelId = selection?.id || 'TN'
  const side = tab === 'compare' ? null : <ZonePanel level={panelLevel} id={panelId} onAction={(kind, data) => setDialog({ kind, data })} />

  return (
    <AppLayout title="Zones and segments" side={side}>
      <div className="d-flex align-items-center justify-content-between mb-2">
        <h1 className="nv-page-title mb-0">Zones and segments</h1>
        <ul className="nav nav-tabs nv-subtabs">
          {[['map', 'Map'], ['compare', 'Compare'], ['quadrant', 'KPI blind spots']].map(([k, l]) => (
            <li className="nav-item" key={k}><button type="button" className={`nav-link${tab === k ? ' active' : ''}`} onClick={() => setTab(k)}>{l}</button></li>
          ))}
        </ul>
      </div>
      {error ? <ErrorAlert error={error} /> : null}
      {tab === 'map' ? (
        <>
          <div className="nv-map-wrap">
            <TunisiaMap scope={scope} rows={rows} layer={layer} selectedId={selection?.id} onSelect={onSelect} />
            <LayerSwitch layer={layer} onChange={actions.setLayer} />
            <Legend layer={layer} />
          </div>
          <ZoneTable rows={rows} level={current.level === 'site' ? 'site' : childLevel} onSelect={onSelect} />
        </>
      ) : null}
      {tab === 'compare' ? <ComparePanel /> : null}
      {tab === 'quadrant' ? <Quadrant onOpenSite={(code) => { actions.drill({ level: 'site', id: code, name: code }); setTab('map') }} /> : null}
      {dialog ? <ActionDialog kind={dialog.kind} zone={dialog.data} onClose={() => setDialog(null)} /> : null}
    </AppLayout>
  )
}

function ZoneTable({ rows, level, onSelect }) {
  if (!rows) return <Loading lines={4} />
  const shown = rows.filter((r) => r.customers > 0).slice(0, 30)
  if (!shown.length) return <p className="nv-empty">No customers in this zone with the current filters.</p>
  return (
    <div className="nv-table-wrap mt-3">
      <div className="nv-caption mb-1">Ranked by share of measured customers below 65 (top 30 {level === 'site' ? 'sites' : `${level}s`}).</div>
      <table className="table table-sm table-hover nv-table">
        <thead><tr><th>{level}</th><th>Bucket</th><th className="text-end">Below 65</th><th className="text-end">Share</th><th className="text-end">Measured</th><th className="text-end">Customers</th><th className="text-end">QoS</th><th>Cause</th></tr></thead>
        <tbody>
          {shown.map((r) => (
            <tr key={r.zone_id} onClick={() => onSelect({ level, id: r.zone_id, name: r.zone_name })} style={{ cursor: 'pointer' }}>
              <td>{r.zone_name}</td><td><BucketChip bucket={r.bucket} /></td>
              <td className="text-end">{fmtInt(r.below_65)}</td><td className="text-end">{fmtShare(r.share_below_65)}</td>
              <td className="text-end">{fmtInt(r.measured)}</td><td className="text-end">{fmtInt(r.customers)}</td>
              <td className="text-end">{r.mean_qos ?? '—'}</td><td>{r.main_cause || '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
