// Tunisia map: governorates → delegations → sites (task F2).
// Self-contained style (no external tiles): the boundary files in public/geo and the site points.
// Colours come from the API rows; a zone with no row or no measured customer is grey ("not evaluated").

import { useEffect, useRef, useState } from 'react'
import { GREY_NE } from '../../lib/colours'
import { layerColour } from './layers'

const STYLE = {
  version: 8,
  sources: {},
  layers: [{ id: 'bg', type: 'background', paint: { 'background-color': '#eef3f7' } }],
}
const TUNISIA_BOUNDS = [[7.5, 30.2], [11.6, 37.6]]

let geoCache = null
async function loadGeo() {
  if (!geoCache) {
    geoCache = Promise.all([
      fetch('/geo/tunisia_governorates.geojson').then((r) => r.json()),
      fetch('/geo/tunisia_delegations.geojson').then((r) => r.json()),
    ]).then(([gov, deleg]) => ({ gov, deleg }))
  }
  return geoCache
}

function bboxOf(features) {
  let minX = 180, minY = 90, maxX = -180, maxY = -90
  const walk = (c) => {
    if (typeof c[0] === 'number') {
      minX = Math.min(minX, c[0]); maxX = Math.max(maxX, c[0]); minY = Math.min(minY, c[1]); maxY = Math.max(maxY, c[1])
    } else c.forEach(walk)
  }
  features.forEach((f) => walk(f.geometry.coordinates))
  return [[minX, minY], [maxX, maxY]]
}

// Sites sharing a position are spread on a small circle so each stays clickable.
function spread(rows) {
  const groups = new Map()
  rows.forEach((r) => {
    if (r.lat == null || r.lon == null) return
    const k = `${r.lat.toFixed(4)},${r.lon.toFixed(4)}`
    if (!groups.has(k)) groups.set(k, [])
    groups.get(k).push(r)
  })
  const out = []
  groups.forEach((g) => {
    g.forEach((r, i) => {
      const a = (2 * Math.PI * i) / g.length
      const d = g.length > 1 ? 0.004 : 0
      out.push({ ...r, plon: r.lon + d * Math.cos(a), plat: r.lat + d * Math.sin(a) })
    })
  })
  return out
}

export default function TunisiaMap({ scope, rows, layer, selectedId, onSelect, height = 560 }) {
  const ref = useRef(null)
  const mapRef = useRef(null)
  const [ready, setReady] = useState(false)
  const [geo, setGeo] = useState(null)
  const [hover, setHover] = useState(null)
  const level = scope[scope.length - 1]
  const childLevel = { national: 'governorate', governorate: 'delegation', delegation: 'site', site: 'site' }[level.level]

  useEffect(() => {
    let cancelled = false
    let map
    ;(async () => {
      const maplibregl = (await import('maplibre-gl')).default
      const g = await loadGeo()
      if (cancelled || !ref.current) return
      setGeo(g)
      map = new maplibregl.Map({ container: ref.current, style: STYLE, bounds: TUNISIA_BOUNDS, attributionControl: false, dragRotate: false })
      map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right')
      map.on('load', () => {
        map.addSource('gov', { type: 'geojson', data: g.gov, promoteId: 'gov_id' })
        map.addSource('deleg', { type: 'geojson', data: g.deleg, promoteId: 'deleg_id' })
        map.addSource('sites', { type: 'geojson', data: { type: 'FeatureCollection', features: [] }, promoteId: 'zone_id' })
        map.addLayer({ id: 'gov-fill', type: 'fill', source: 'gov', paint: { 'fill-color': ['coalesce', ['feature-state', 'colour'], GREY_NE], 'fill-opacity': ['case', ['boolean', ['feature-state', 'dim'], false], 0.15, 0.85] } })
        map.addLayer({ id: 'deleg-fill', type: 'fill', source: 'deleg', paint: { 'fill-color': ['coalesce', ['feature-state', 'colour'], GREY_NE], 'fill-opacity': ['case', ['boolean', ['feature-state', 'dim'], false], 0.08, 0.85] }, layout: { visibility: 'none' } })
        map.addLayer({ id: 'deleg-line', type: 'line', source: 'deleg', paint: { 'line-color': '#fff', 'line-width': 0.6 }, layout: { visibility: 'none' } })
        map.addLayer({ id: 'gov-line', type: 'line', source: 'gov', paint: { 'line-color': '#fff', 'line-width': 1.4 } })
        map.addLayer({ id: 'sel-gov', type: 'line', source: 'gov', paint: { 'line-color': '#000', 'line-width': ['case', ['boolean', ['feature-state', 'selected'], false], 3, 0] } })
        map.addLayer({ id: 'sel-deleg', type: 'line', source: 'deleg', paint: { 'line-color': '#000', 'line-width': ['case', ['boolean', ['feature-state', 'selected'], false], 3, 0] } })
        map.addLayer({ id: 'sites', type: 'circle', source: 'sites', paint: {
          'circle-radius': ['interpolate', ['linear'], ['get', 'customers'], 0, 4, 200, 7, 1000, 11],
          'circle-color': ['coalesce', ['get', 'colour'], GREY_NE],
          'circle-stroke-color': ['case', ['boolean', ['feature-state', 'selected'], false], '#000', '#fff'],
          'circle-stroke-width': ['case', ['boolean', ['feature-state', 'selected'], false], 3, 1],
        } })
        setReady(true)
      })
      mapRef.current = map
    })()
    return () => { cancelled = true; if (map) map.remove(); mapRef.current = null }
  }, [])

  // Colour, visibility and zoom follow the scope and the rows.
  useEffect(() => {
    const map = mapRef.current
    if (!ready || !map || !geo) return
    const byId = new Map((rows || []).map((r) => [r.zone_id, r]))
    const showDeleg = childLevel === 'delegation' || childLevel === 'site'
    map.setLayoutProperty('deleg-fill', 'visibility', showDeleg ? 'visible' : 'none')
    map.setLayoutProperty('deleg-line', 'visibility', showDeleg ? 'visible' : 'none')
    const govId = scope.find((s) => s.level === 'governorate')?.id
    const delegId = scope.find((s) => s.level === 'delegation')?.id
    geo.gov.features.forEach((f) => {
      const id = f.properties.gov_id
      const r = childLevel === 'governorate' ? byId.get(id) : null
      map.setFeatureState({ source: 'gov', id }, { colour: r ? layerColour(layer, r) : (childLevel === 'governorate' ? GREY_NE : '#dde3e8'), dim: !!govId && id !== govId, selected: id === selectedId })
    })
    geo.deleg.features.forEach((f) => {
      const id = f.properties.deleg_id
      const r = childLevel === 'delegation' ? byId.get(id) : null
      const inScope = (!govId || f.properties.gov_id === govId) && (!delegId || id === delegId)
      map.setFeatureState({ source: 'deleg', id }, { colour: r ? layerColour(layer, r) : (childLevel === 'site' ? '#f4f6f8' : GREY_NE), dim: !inScope, selected: id === selectedId })
    })
    const sites = childLevel === 'site' ? spread(rows || []) : []
    map.getSource('sites').setData({ type: 'FeatureCollection', features: sites.map((r) => ({
      type: 'Feature', id: r.zone_id, geometry: { type: 'Point', coordinates: [r.plon, r.plat] },
      properties: { zone_id: r.zone_id, customers: r.customers || 0, colour: layerColour(layer, r) },
    })) })
    if (selectedId && childLevel === 'site') map.setFeatureState({ source: 'sites', id: selectedId }, { selected: true })
    let feats = geo.gov.features
    if (delegId) feats = geo.deleg.features.filter((f) => f.properties.deleg_id === delegId)
    else if (govId) feats = geo.gov.features.filter((f) => f.properties.gov_id === govId)
    map.fitBounds(govId || delegId ? bboxOf(feats) : TUNISIA_BOUNDS, { padding: 30, duration: 600, maxZoom: 12 })
  }, [ready, geo, rows, layer, scope, childLevel, selectedId])

  // Clicks and hover.
  useEffect(() => {
    const map = mapRef.current
    if (!ready || !map) return
    const target = childLevel === 'governorate' ? 'gov-fill' : childLevel === 'delegation' ? 'deleg-fill' : 'sites'
    const byId = new Map((rows || []).map((r) => [r.zone_id, r]))
    const idOf = (f) => f.properties.zone_id || f.properties.deleg_id || f.properties.gov_id
    const nameOf = (f) => f.properties.deleg_name || f.properties.gov_name || f.properties.zone_id
    const inScope = (f) => {
      const govId = scope.find((s) => s.level === 'governorate')?.id
      return !govId || !f.properties.gov_id || f.properties.gov_id === govId
    }
    const click = (e) => {
      const f = e.features?.[0]
      if (!f || !inScope(f)) return
      const id = idOf(f)
      onSelect?.({ level: childLevel, id, name: byId.get(id)?.zone_name || nameOf(f), row: byId.get(id) })
    }
    const move = (e) => {
      const f = e.features?.[0]
      map.getCanvas().style.cursor = f && inScope(f) ? 'pointer' : ''
      setHover(f && inScope(f) ? { x: e.point.x, y: e.point.y, id: idOf(f), name: byId.get(idOf(f))?.zone_name || nameOf(f), row: byId.get(idOf(f)) } : null)
    }
    const leave = () => { map.getCanvas().style.cursor = ''; setHover(null) }
    map.on('click', target, click)
    map.on('mousemove', target, move)
    map.on('mouseleave', target, leave)
    return () => { map.off('click', target, click); map.off('mousemove', target, move); map.off('mouseleave', target, leave) }
  }, [ready, rows, childLevel, scope, onSelect])

  return (
    <div className="nv-map" style={{ height }}>
      <div ref={ref} className="nv-map-canvas" role="region" aria-label={`Map of ${level.name}, coloured by ${layer}`} />
      {hover ? (
        <div className="nv-map-tip" style={{ left: hover.x + 12, top: hover.y + 12 }}>
          <strong>{hover.name}</strong>
          {hover.row ? <TipBody layer={layer} row={hover.row} /> : <div className="nv-caption">Not evaluated</div>}
        </div>
      ) : null}
    </div>
  )
}

function TipBody({ layer, row }) {
  const pct = (v) => (v == null ? 'n.e.' : `${Math.round(v * 100)} %`)
  if (layer === 'network') return <div>QoS {row.mean_qos ?? 'n.e.'}/100 · {row.sites_below_65 ?? 0} sites below 65</div>
  if (layer === 'churn') return <div>Churn risk {pct(row.churn_rate)} · {row.churn_expected ?? '—'} expected</div>
  if (layer === 'complaints') return <div>{row.complaints_per_1000 ?? '—'} complaints per 1,000</div>
  return <div>{pct(row.share_below_65)} below 65 · {row.measured ?? 0} measured of {row.customers ?? 0}</div>
}
