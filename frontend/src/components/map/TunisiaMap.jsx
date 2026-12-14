// NetVision map (odc-tsyP/src/main.js + pages/index.js markup + style.css), used as is:
// initMap, addMapLayers (sectors-fill/outline, cells-heatmap, cells-points, cells-labels,
// cells-congested-ring, sites-circle), setupMapInteractions (flyTo, popup), setViewMode,
// setVisualizationMode, switchBasemap, legend, cell-info-panel, loading overlay.
// On top: the governorate / delegation separation coloured by customer experience.
import { useEffect, useMemo, useRef, useState } from 'react';
import { MapSkeleton } from '@/components/ui/Skeleton';
import Link from 'next/link';
import maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import { BUCKETS, GRID, grid, isNum } from '@/lib/format';
import { api } from '@/lib/api';
import LayerMenu from './LayerMenu';

// Kept for the life of the tab, so leaving the map and coming back costs nothing:
// the last camera (and the selection it framed), and the 4G sectors from the inventory (~1.6 MB).
let lastCam = null;
const sectorsMemo = { map: null, p: null };

export const METRICS = [
  { id: 'share', label: 'Below 65', field: 'share_below_65' },
  { id: 'score', label: 'Score', field: 'mean_score' },
  { id: 'qoe', label: 'QoE', field: 'mean_qoe' },
  { id: 'qos', label: 'QoS', field: 'mean_qos' },
  { id: 'churn', hint: '% expected', group: 'Customers', label: 'Churn', field: 'churn_rate', ranked: true, unit: ' %', title: 'Expected churn rate' },
  { id: 'complaints', hint: 'per 1,000', group: 'Customers', label: 'Contacts', field: 'complaints_per_1000', ranked: true, unit: '', title: 'Contacts per 1,000 customers, 3 months' },
  { id: 'silent', hint: 'per 1,000', group: 'Customers', label: 'Silent sufferers', field: 'silent_per_1000', ranked: true, unit: '', title: 'Silent sufferers per 1,000 customers' },
  { id: 'forecast', hint: 'next 4 wks', group: 'Network', label: 'Forecast', field: 'forecast_p50', ranked: true, higherIsBetter: true, unit: '', title: 'Forecast network score, next 4 weeks (M8, P50)' },
  { id: 'tech', hint: '% of sites', group: 'Network', label: '5G coverage', field: 'share_5g', ranked: true, higherIsBetter: true, unit: ' %', title: 'Sites with 5G' },
  { id: 'typology', hint: '% technical', group: 'Customers', label: 'Contact types (T2)', field: 'technical_share', ranked: true, unit: ' %', title: 'Technical share of typed contacts' },
  { id: 'incidents', hint: 'per site', group: 'Network', label: 'Incidents', field: 'incidents_per_site', ranked: true, unit: '', title: 'Network incidents per site, 2026' },
  { id: 'prb', hint: '% load', group: 'Network', label: 'Radio load (PRB)', field: 'prb_load', ranked: true, unit: ' %', title: 'Downlink PRB load of the 4G sites, radio KPI' },
  { id: 'thr', hint: 'Mbps', group: 'Network', label: 'User throughput', field: 'dl_thr_mbps', ranked: true, higherIsBetter: true, unit: ' Mbps', title: 'Downlink user throughput of the 4G sites, radio KPI' },
];
const MAIN_METRICS = ['share', 'score', 'qoe', 'qos'];
const RANK_COLOURS = ['#4caf50', '#ffd54f', '#ff9100', '#ef5350'];

// Churn and contacts have no official grid: zones are coloured by quartile of the zones shown.
function quartiles(rows, field) {
  const v = (rows || []).map((r) => r[field]).filter(isNum).sort((a, b) => a - b);
  if (v.length < 4) return null;
  const q = (p) => v[Math.floor(p * (v.length - 1))];
  return [q(0.25), q(0.5), q(0.75)];
}

const CONFIG = {
  DEFAULT_BEAMWIDTH: 60,
  DEFAULT_RADIUS_METERS: 400,
  MIN_RADIUS: 150,
  MAX_RADIUS: 2000,
  SECTOR_ARC_STEPS: 16,
  CQI_THRESHOLD: 7,          // Orange dictionary, 4G: CQI bad below 7
  PRB_DEGRADED: 78,          // PRB load: good up to 78 %, degraded to 80 %, bad above 80 %
  PRB_BAD: 80,
  HEATMAP_OPACITY: 0.8,
  // The data has no antenna azimuth: every site is drawn as the usual three sectors.
  SECTOR_AZIMUTHS: [0, 120, 240],
  BAND_RADIUS: { 20: 1500, 8: 1200, 3: 800, 1: 600, 7: 500, 38: 400, 40: 350, 41: 300 },
  COLORS: {
    // original site colours: load reads as a traffic light (orange = congested ... green = healthy, blue = idle)
    CONGESTED: '#FF7900', HIGH_LOAD: '#FFB74D', MEDIUM_LOAD: '#FDD835', LOW_LOAD: '#AED581',
    HEALTHY: '#66BB6A', IDLE: '#90CAF9', NO_DATA: '#9E9E9E', SITE_MARKER: '#FF7900', CQI_POOR: '#E53935',
  },
  BASEMAPS: {
    satellite: { label: 'Satellite', tiles: ['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'], attribution: '&copy; Esri' },
    dark: { label: 'Dark', tiles: ['https://tiles.stadiamaps.com/tiles/alidade_smooth_dark/{z}/{x}/{y}.png'], attribution: '&copy; Stadia Maps' },
    streets: { label: 'Streets', tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'], attribution: '&copy; OpenStreetMap' },
    light: { label: 'Light', tiles: ['https://tiles.stadiamaps.com/tiles/alidade_smooth/{z}/{x}/{y}.png'], attribution: '&copy; Stadia Maps' },
  },
};
const TUNISIA = [[7.4, 30.2], [11.7, 37.6]];
// What the map may ever show: Tunisia plus a thin margin on every side.
const VIEW_BOX = [[2.2, 29.6], [16.8, 37.9]];
const MIN_ZOOM = 5.4;
const EMPTY = { type: 'FeatureCollection', features: [] };

// ---------- prototype helpers (main.js) ----------
function destination([lng, lat], km, bearingDeg) {
  const R = 6371.0088; const d = km / R; const b = (bearingDeg * Math.PI) / 180;
  const p1 = (lat * Math.PI) / 180; const l1 = (lng * Math.PI) / 180;
  const p2 = Math.asin(Math.sin(p1) * Math.cos(d) + Math.cos(p1) * Math.sin(d) * Math.cos(b));
  const l2 = l1 + Math.atan2(Math.sin(b) * Math.sin(d) * Math.cos(p1), Math.cos(d) - Math.sin(p1) * Math.sin(p2));
  return [(l2 * 180) / Math.PI, (p2 * 180) / Math.PI];
}

function createSectorPolygon(center, radiusMeters, azimuth, beamwidth, steps = CONFIG.SECTOR_ARC_STEPS) {
  const start = azimuth - beamwidth / 2;
  const coords = [center];
  for (let i = 0; i <= steps; i += 1) coords.push(destination(center, radiusMeters / 1000, start + (i / steps) * beamwidth));
  coords.push(center);
  return [coords];
}

function calculateCellRadius(band) {
  const r = CONFIG.BAND_RADIUS[band] || CONFIG.DEFAULT_RADIUS_METERS;
  return Math.max(CONFIG.MIN_RADIUS, Math.min(CONFIG.MAX_RADIUS, r));
}

function getLoadColor(load, isCongested, cqi) {
  const C = CONFIG.COLORS;
  if (isCongested) return C.CONGESTED;
  if (isNum(cqi) && cqi < CONFIG.CQI_THRESHOLD) return C.CQI_POOR;
  if (!isNum(load)) return C.NO_DATA;
  if (load === 0) return C.IDLE;
  if (load < 30) return C.HEALTHY;
  if (load < 50) return C.LOW_LOAD;
  if (load <= CONFIG.PRB_DEGRADED) return C.MEDIUM_LOAD;
  if (load <= CONFIG.PRB_BAD) return C.HIGH_LOAD;
  return C.CONGESTED;
}

function getCellStatus(r) {
  if (!isNum(r.prb_load)) return 'no-data';
  if (r.prb_load > CONFIG.PRB_BAD) return 'congested';
  if (isNum(r.cqi) && r.cqi < CONFIG.CQI_THRESHOLD) return 'poor-cqi';
  if (r.prb_load === 0) return 'idle';
  if (r.prb_load > CONFIG.PRB_DEGRADED) return 'high-load';
  return 'normal';
}

const FLAGGED = ['any', ['to-boolean', ['get', 'congested']], ['to-boolean', ['get', 'hotspot']]];
// the selected site's zone: its colour mixed with white (pastel), fairly opaque so the imagery calms down
const PALE_MIX = 0.7;
const PALE_OPACITY = 0.8;
// only once zoomed in on the site, where its sectors are read; zoomed out the zone keeps its normal colour
const PALE_ZOOM = [11.5, 12.5];
// the chosen imada: the same pale tint, at every zoom, so it never turns see-through
const ZONE_SEL_OPACITY = 0.5;
function pale(hex) {
  const m = /^#?([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(hex || '');
  if (!m) return '#f2f2f2';
  return `#${m.slice(1).map((h) => Math.round(parseInt(h, 16) + (255 - parseInt(h, 16)) * PALE_MIX).toString(16).padStart(2, '0')).join('')}`;
}
const STATUS_TEXT = { congested: 'Congested', 'poor-cqi': 'Poor CQI', 'high-load': 'High load', normal: 'Normal', idle: 'Idle', 'no-data': 'No data' };
const STATUS_CLASS = { congested: 'congested', 'poor-cqi': 'warning', 'high-load': 'warning', normal: 'normal', idle: 'normal', 'no-data': '' };
const formatNumber = (v, d = 1) => (isNum(v) ? Number(v).toFixed(d) : 'N/A');
const formatThroughput = (kbps) => (!isNum(kbps) ? 'N/A' : kbps >= 1000 ? `${(kbps / 1000).toFixed(1)} Mbps` : `${kbps.toFixed(0)} Kbps`);

// ---------- customer layer ----------
function colourOf(row, metric, scale) {
  const m = METRICS.find((x) => x.id === metric);
  if (m.ranked) {
    const v = row?.[m.field];
    if (!isNum(v) || !scale) return CONFIG.COLORS.NO_DATA;
    const q = v <= scale[0] ? 0 : v <= scale[1] ? 1 : v <= scale[2] ? 2 : 3;
    return RANK_COLOURS[m.higherIsBetter ? 3 - q : q];
  }
  if (!row || !row.measured) return CONFIG.COLORS.NO_DATA;
  if (metric === 'share') return (BUCKETS[row.bucket] || BUCKETS.ne).c;
  const v = row[METRICS.find((m) => m.id === metric).field];
  return isNum(v) ? grid(v).c : CONFIG.COLORS.NO_DATA;
}

function bounds(feature) {
  let x0 = 180; let y0 = 90; let x1 = -180; let y1 = -90;
  const walk = (a) => { if (typeof a[0] === 'number') { x0 = Math.min(x0, a[0]); y0 = Math.min(y0, a[1]); x1 = Math.max(x1, a[0]); y1 = Math.max(y1, a[1]); } else a.forEach(walk); };
  walk(feature.geometry.coordinates);
  return [[x0, y0], [x1, y1]];
}

function decorate(fc, rows, key, metric) {
  if (!fc) return EMPTY;
  const byId = new Map((rows || []).map((r) => [String(r.id), r]));
  const m = METRICS.find((x) => x.id === metric);
  const scale = m.ranked ? quartiles(rows, m.field) : null;
  return {
    ...fc,
    features: fc.features.map((f) => {
      const row = byId.get(f.properties[key]);
      return { ...f, properties: { ...f.properties, color: colourOf(row, metric, scale), share: row?.share_below_65 ?? null, churn: row?.churn_rate ?? null, contacts: row?.complaints_per_1000 ?? null,
        tech_share: row?.technical_share ?? null, top_typology: row?.top_typology ?? null, incidents: row?.incidents ?? null, incidents_major: row?.incidents_major ?? null, below: row?.below_65 ?? 0, measured: row?.measured ?? 0, score: row?.mean_score ?? null,
        served: row?.served ? 1 : 0, served_by: row?.served_by ?? null, served_km: row?.served_km ?? null } };
    }),
  };
}

function buildSites(rows) {
  const sites = (rows || []).filter((r) => isNum(r.latitude) && isNum(r.longitude)).map((r) => {
    const status = getCellStatus(r);
    return {
      ...r,
      center: [r.longitude, r.latitude],
      status,
      color: getLoadColor(r.prb_load, status === 'congested', r.cqi),
      congested: status === 'congested',
      hotspot: (r.share_below_65 || 0) >= 35 && (r.measured || 0) > 0,
    };
  });
  return sites;
}

function pointsFc(sites) {
  return {
    type: 'FeatureCollection',
    features: sites.map((s, i) => ({
      type: 'Feature', id: i,
      geometry: { type: 'Point', coordinates: s.center },
      properties: {
        id: i, site_name: String(s.id), ville: s.ville || s.name, status: s.status, color: s.color, opacity: s.status === 'no-data' ? 0.4 : 0.85,
        load: s.prb_load ?? 0, cqi: s.cqi, congested: s.congested, hotspot: s.hotspot,
        below: s.below_65 || 0, measured: s.measured || 0, share: s.share_below_65, score: s.mean_score,
      },
    })),
  };
}

// The inventory's 4G sectors of a site (azimuth, band, tilt); the default three when the site has none.
const sectorsOf = (s, real) => real?.get(String(s.id)) || CONFIG.SECTOR_AZIMUTHS.map((az) => ({ azimuth: az, band: s.band, assumed: true }));

function sectorsFc(sites, scale = 1, real = null) {
  const features = [];
  sites.forEach((s) => {
    sectorsOf(s, real).forEach((sec, k) => {
      const radius = calculateCellRadius(sec.band ?? s.band) * scale;
      features.push({
        type: 'Feature', id: features.length,
        geometry: { type: 'Polygon', coordinates: createSectorPolygon(s.center, radius, sec.azimuth, CONFIG.DEFAULT_BEAMWIDTH) },
        properties: { site_name: String(s.id), sector: k + 1, azimuth: sec.azimuth, band: sec.band ?? s.band, status: s.status, color: s.color, opacity: s.status === 'no-data' ? 0.25 : 0.45 },
      });
    });
  });
  return { type: 'FeatureCollection', features };
}

// popup: a level tick and the zone name, then the figures as label / value rows
function popupNode(title, colour, lines) {
  const root = document.createElement('div');
  Object.assign(root.style, { padding: '12px 14px', fontFamily: "'Inter', 'Segoe UI', sans-serif", minWidth: '200px', color: '#eceef2' });
  const t = document.createElement('div');
  Object.assign(t.style, { display: 'flex', alignItems: 'center', gap: '8px', fontWeight: '600', fontSize: '14px', marginBottom: '8px' });
  const tick = document.createElement('span');
  Object.assign(tick.style, { width: '9px', height: '9px', borderRadius: '2px', background: colour, flex: 'none' });
  t.appendChild(tick); t.appendChild(document.createTextNode(title));
  const body = document.createElement('div');
  Object.assign(body.style, { fontSize: '12px', color: 'var(--text-2)', display: 'grid', gap: '3px' });
  lines.forEach((line) => {
    const row = document.createElement('div');
    const i = line.indexOf(': ');
    if (i > 0) {
      Object.assign(row.style, { display: 'flex', justifyContent: 'space-between', gap: '14px' });
      const k = document.createElement('span'); k.textContent = line.slice(0, i); k.style.color = 'var(--muted)';
      const v = document.createElement('span'); v.textContent = line.slice(i + 2); Object.assign(v.style, { color: 'var(--text)', fontWeight: '500', fontVariantNumeric: 'tabular-nums' });
      row.appendChild(k); row.appendChild(v);
    } else {
      row.textContent = line;
      if (/^Click/.test(line)) Object.assign(row.style, { color: 'var(--orange-2)', marginTop: '4px' });
    }
    body.appendChild(row);
  });
  root.appendChild(t); root.appendChild(body);
  return root;
}

// basemaps keep their full original colours (the user rejected a toned-down satellite)
const SAT_PAINT = { 'raster-saturation': 0, 'raster-brightness-max': 1, 'raster-contrast': 0 };
const RASTER_PAINT = { satellite: SAT_PAINT, dark: SAT_PAINT, streets: SAT_PAINT, light: SAT_PAINT };

export default function TunisiaMap({ govGeo, delGeo, govRows, delRows, siteRows, scope, metric, onMetric, onGov, onDeleg, onSite, onClearSite,
  by = 'governorate', partGeo, partRows, imadaGeo, imadaRows, onPart, onImada }) {
  const node = useRef(null);
  const mapRef = useRef(null);
  const popupRef = useRef(null);
  const handlers = useRef({});
  const hoverRef = useRef({ src: null, id: null });
  const introDone = useRef(false);
  const scopeKey = useRef('');
  const restored = useRef(lastCam); // the camera saved by the previous visit, read before this map saves its own
  scopeKey.current = `${by}|${scope.part || ''}|${scope.gov || ''}|${scope.deleg || ''}|${scope.imada || ''}|${scope.site || ''}`;
  const scopeRef = useRef(scope); scopeRef.current = scope;
  // regions or districts drawn instead of the governorates, at country level only
  const partOn = by !== 'governorate' && !scope.gov;
  const partKey = by === 'district' ? 'district_id' : 'region_id';
  const [ready, setReady] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState(null);
  const [basemap, setBasemap] = useState('satellite');
  const [view3d, setView3d] = useState(true);
  const [viz, setViz] = useState('sectors');
  const [legendOpen, setLegendOpen] = useState(true);
  const [full, setFull] = useState(false);
  const [orbit, setOrbit] = useState(false);
  handlers.current = { onGov, onDeleg, onSite, onPart, onImada };

  const sites = useMemo(() => buildSites(siteRows), [siteRows]);
  // real 4G sectors from the inventory (azimuth, band, tilt), loaded once
  const [realSectors, setRealSectors] = useState(sectorsMemo.map);
  useEffect(() => {
    if (sectorsMemo.map) return;
    sectorsMemo.p = sectorsMemo.p || api.get('/sites/sectors').then((d) => {
      const m = new Map();
      (d.rows || []).forEach((x) => { if (!m.has(x.site_code)) m.set(x.site_code, []); m.get(x.site_code).push(x); });
      sectorsMemo.map = m.size ? m : null;
      return sectorsMemo.map;
    }).catch(() => { sectorsMemo.p = null; return null; });
    let live = true;
    sectorsMemo.p.then((m) => live && setRealSectors(m));
    return () => { live = false; };
  }, []);
  const siteByName = useMemo(() => new Map(sites.map((s) => [String(s.id), s])), [sites]);
  const govSrc = useMemo(() => decorate(govGeo, govRows, 'gov_id', metric), [govGeo, govRows, metric]);
  const delSrc = useMemo(() => decorate(delGeo, delRows, 'deleg_id', metric), [delGeo, delRows, metric]);
  const partSrc = useMemo(() => {
    const fc = decorate(partGeo, partRows, partKey, metric);
    return { ...fc, features: fc.features.map((f) => ({ ...f, properties: { ...f.properties, pid: f.properties[partKey] } })) };
  }, [partGeo, partRows, partKey, metric]);
  const imadaSrc = useMemo(() => decorate(imadaGeo, imadaRows, 'imada_id', metric), [imadaGeo, imadaRows, metric]);
  // imada names, written at each imada's centre inside the open delegation
  const imadaLabels = useMemo(() => ({ type: 'FeatureCollection', features: (imadaGeo?.features || [])
    .filter((f) => f.properties.deleg_id === scope.deleg)
    .map((f) => ({ type: 'Feature', geometry: { type: 'Point', coordinates: [f.properties.center_lon, f.properties.center_lat] }, properties: { name: f.properties.imada_name } })) }),
  [imadaGeo, scope.deleg]);
  const dataLoading = !govGeo || !govRows || !siteRows;
  const selected = scope.site ? siteByName.get(scope.site) : null;

  // initMap
  useEffect(() => {
    if (!node.current || mapRef.current) return undefined;
    let map;
    try {
      map = new maplibregl.Map({
        container: node.current,
        style: {
          version: 8,
          glyphs: 'https://demotiles.maplibre.org/font/{fontstack}/{range}.pbf',
          sources: { basemap: { type: 'raster', tiles: CONFIG.BASEMAPS.satellite.tiles, tileSize: 256, attribution: CONFIG.BASEMAPS.satellite.attribution } },
          layers: [{ id: 'basemap-layer', type: 'raster', source: 'basemap', minzoom: 0, maxzoom: 22, paint: SAT_PAINT }],
        },
        // back on the page: open where the user left the camera, with no opening flight
        ...(restored.current
          ? { center: restored.current.center, zoom: restored.current.zoom, pitch: restored.current.pitch, bearing: restored.current.bearing }
          : { bounds: TUNISIA, fitBoundsOptions: { padding: 40 }, pitch: 0, bearing: 0 }),
        minZoom: MIN_ZOOM,
        // The visible area never leaves this box around Tunisia: no Europe, no deep Sahara.
        maxBounds: VIEW_BOX,
        antialias: false,
      });
    } catch (e) {
      setError(e?.message || 'WebGL is not available.');
      return undefined;
    }
    map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), 'bottom-right');
    map.addControl(new maplibregl.ScaleControl({ unit: 'metric' }), 'bottom-left');
    mapRef.current = map;
    window.__netvisionMap = map;
    map.on('moveend', () => {
      const c = map.getCenter();
      lastCam = { center: [c.lng, c.lat], zoom: map.getZoom(), pitch: map.getPitch(), bearing: map.getBearing(), scope: scopeKey.current };
    });
    popupRef.current = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 15 });
    setProgress(20);

    map.on('load', () => {
      setProgress(55);
      // administrative separation: governorates, delegations
      // boundaries: Map Tunisia (OSM, ODbL), credited as its licence asks
      map.addSource('gov', { type: 'geojson', data: EMPTY, promoteId: 'gov_id', attribution: '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors · <a href="https://github.com/Alaa-Taieb/map-tunisia" target="_blank" rel="noopener">Map Tunisia</a>' });
      map.addSource('del', { type: 'geojson', data: EMPTY, promoteId: 'deleg_id' });
      const hoverOpacity = (base) => ['case', ['boolean', ['feature-state', 'hover'], false], base + 0.2, base];
      map.addLayer({ id: 'gov-fill', type: 'fill', source: 'gov', paint: { 'fill-color': ['get', 'color'], 'fill-opacity': hoverOpacity(0.45), 'fill-opacity-transition': { duration: 300 } } });
      map.addLayer({ id: 'gov-line', type: 'line', source: 'gov', paint: { 'line-color': '#f3f3f3', 'line-width': ['case', ['boolean', ['feature-state', 'hover'], false], 2.5, 1], 'line-opacity': 0.55 } });
      // economic regions or districts (country level), drawn over the governorates
      map.addSource('part', { type: 'geojson', data: EMPTY, promoteId: 'pid' });
      map.addLayer({ id: 'part-fill', type: 'fill', source: 'part', layout: { visibility: 'none' }, paint: { 'fill-color': ['get', 'color'], 'fill-opacity': hoverOpacity(0.5) } });
      map.addLayer({ id: 'part-line', type: 'line', source: 'part', layout: { visibility: 'none' }, paint: { 'line-color': '#ffffff', 'line-width': 2.2, 'line-opacity': 0.85 } });
      map.addLayer({ id: 'del-fill', type: 'fill', source: 'del', filter: ['==', ['get', 'gov_id'], '__none__'], paint: { 'fill-color': ['get', 'color'], 'fill-opacity': hoverOpacity(0.4), 'fill-opacity-transition': { duration: 300 } } });
      map.addLayer({ id: 'del-line', type: 'line', source: 'del', filter: ['==', ['get', 'gov_id'], '__none__'], paint: { 'line-color': '#f3f3f3', 'line-width': ['case', ['boolean', ['feature-state', 'hover'], false], 2.2, 0.8], 'line-opacity': 0.5 } });
      // imadas (sectors) of the open delegation
      map.addSource('imada', { type: 'geojson', data: EMPTY, promoteId: 'imada_id' });
      map.addLayer({ id: 'imada-fill', type: 'fill', source: 'imada', filter: ['==', ['get', 'deleg_id'], '__none__'], paint: { 'fill-color': ['get', 'color'], 'fill-opacity': hoverOpacity(0.4) } });
      map.addLayer({ id: 'imada-line', type: 'line', source: 'imada', filter: ['==', ['get', 'deleg_id'], '__none__'], paint: { 'line-color': '#f3f3f3', 'line-width': ['case', ['boolean', ['feature-state', 'hover'], false], 2, 0.8], 'line-opacity': 0.7, 'line-dasharray': [2, 1.5] } });
      map.addLayer({ id: 'imada-inner', type: 'line', source: 'imada', filter: ['==', ['get', 'deleg_id'], '__none__'], paint: { 'line-color': '#ffffff', 'line-width': 1.4, 'line-opacity': 0.85 } });
      map.addSource('imada-lbl', { type: 'geojson', data: EMPTY });
      map.addSource('zone-sel', { type: 'geojson', data: EMPTY });
      map.addLayer({ id: 'zone-sel', type: 'fill', source: 'zone-sel', paint: { 'fill-color': ['get', 'pale'], 'fill-opacity': ZONE_SEL_OPACITY } });
      map.addSource('site-area', { type: 'geojson', data: EMPTY });
      map.addLayer({ id: 'site-area', type: 'fill', source: 'site-area', paint: { 'fill-color': ['get', 'pale'],
        'fill-opacity': ['interpolate', ['linear'], ['zoom'], PALE_ZOOM[0], 0, PALE_ZOOM[1], PALE_OPACITY] } });
      map.addLayer({ id: 'gov-sel', type: 'line', source: 'gov', filter: ['==', ['get', 'gov_id'], ''], paint: { 'line-color': CONFIG.COLORS.CONGESTED, 'line-width': 3, 'line-blur': 0.5 } });
      map.addLayer({ id: 'del-sel', type: 'line', source: 'del', filter: ['==', ['get', 'deleg_id'], ''], paint: { 'line-color': CONFIG.COLORS.CONGESTED, 'line-width': 3, 'line-blur': 0.5 } });
      map.addLayer({ id: 'part-sel', type: 'line', source: 'part', filter: ['==', ['get', 'pid'], ''], paint: { 'line-color': CONFIG.COLORS.CONGESTED, 'line-width': 3.5, 'line-blur': 0.5 } });
      map.addLayer({ id: 'imada-sel', type: 'line', source: 'imada', filter: ['==', ['get', 'imada_id'], ''], paint: { 'line-color': CONFIG.COLORS.CONGESTED, 'line-width': 2.5, 'line-blur': 0.4 } });

      // addMapLayers (prototype)
      map.addSource('sectors', { type: 'geojson', data: EMPTY });
      // the sectors of the clicked site only
      map.addLayer({ id: 'sectors-fill', type: 'fill', source: 'sectors', paint: { 'fill-color': ['get', 'color'], 'fill-opacity': ['coalesce', ['get', 'opacity'], 0.45] } });
      map.addLayer({ id: 'sectors-outline', type: 'line', source: 'sectors', paint: {
        'line-color': '#f3f3f3', 'line-width': ['interpolate', ['linear'], ['zoom'], 12, 0.5, 15, 1.1],
        'line-opacity': ['interpolate', ['linear'], ['zoom'], 12, ['case', ['==', ['get', 'status'], 'no-data'], 0.03, 0.09], 15, ['case', ['==', ['get', 'status'], 'no-data'], 0.03, 0.2]] } });

      map.addSource('cells', { type: 'geojson', data: EMPTY });
      map.addLayer({ id: 'cells-heatmap', type: 'heatmap', source: 'cells', maxzoom: 22, layout: { visibility: 'none' }, paint: {
        'heatmap-weight': ['interpolate', ['linear'], ['coalesce', ['get', 'load'], 0], 0, 0.1, 100, 1],
        'heatmap-radius': ['interpolate', ['exponential', 2], ['zoom'], 0, 1, 10, 10, 15, 100],
        'heatmap-intensity': ['interpolate', ['linear'], ['zoom'], 10, 1, 15, 5],
        'heatmap-opacity': ['interpolate', ['linear'], ['zoom'], 8, CONFIG.HEATMAP_OPACITY, 15, 0.95],
        'heatmap-color': ['interpolate', ['linear'], ['heatmap-density'], 0.0, 'rgba(0,0,0,0)', 0.1, 'rgb(0, 0, 255)', 0.4, 'rgb(0, 200, 100)', 0.7, 'rgb(255, 0, 0)', 0.95, 'rgb(128, 0, 128)'],
      } });
      // customer hotspot: pulsing halo where >= 35 % of measured customers are below 65
      map.addLayer({ id: 'cells-hotspot-pulse', type: 'circle', source: 'cells', minzoom: 7, filter: ['==', ['get', 'hotspot'], true], paint: {
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 7, 7, 12, 11, 16, 16], 'circle-color': 'rgba(229,57,53,0.12)',
        'circle-stroke-color': '#E53935', 'circle-stroke-width': 1.5, 'circle-stroke-opacity': 0.85, 'circle-pitch-alignment': 'map' } });
      map.addLayer({ id: 'cells-points', type: 'circle', source: 'cells', paint: {
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 5, 2.5, 8, 4, 12, 6, 16, 10],
        'circle-color': ['coalesce', ['get', 'color'], CONFIG.COLORS.NO_DATA],
        // country view: only the sites that need attention; every site appears from regional zoom
        'circle-opacity': ['interpolate', ['linear'], ['zoom'], 7, ['case', FLAGGED, 0.95, 0], 8.5, ['coalesce', ['get', 'opacity'], 0.8]],
        'circle-stroke-opacity': ['interpolate', ['linear'], ['zoom'], 7, ['case', FLAGGED, 1, 0], 8.5, 1],
        'circle-stroke-color': '#ffffff', 'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 5, 0.6, 9, 1.5] } });
      map.addLayer({ id: 'imada-names', type: 'symbol', source: 'imada-lbl', layout: {
        'text-field': ['get', 'name'], 'text-font': ['Open Sans Regular', 'Arial Unicode MS Regular'], 'text-size': 12, 'text-max-width': 8 },
        paint: { 'text-color': '#ffffff', 'text-halo-color': 'rgba(0,0,0,0.75)', 'text-halo-width': 1.4 } });
      map.addLayer({ id: 'cells-labels', type: 'symbol', source: 'cells', minzoom: 13, layout: {
        'text-field': ['get', 'site_name'], 'text-font': ['Open Sans Regular', 'Arial Unicode MS Regular'], 'text-size': 11, 'text-offset': [0, 1.2] },
        paint: { 'text-color': '#ffffff', 'text-halo-color': 'rgba(0,0,0,0.6)', 'text-halo-width': 1 } });
      map.addLayer({ id: 'cells-congested-ring', type: 'circle', source: 'cells', paint: {
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 8, 6, 12, 9, 16, 14], 'circle-color': 'rgba(0,0,0,0)',
        'circle-stroke-color': CONFIG.COLORS.CONGESTED, 'circle-stroke-width': 3, 'circle-stroke-opacity': ['case', ['get', 'congested'], 1, 0] } });
      map.addLayer({ id: 'sites-selected', type: 'circle', source: 'cells', filter: ['==', ['get', 'site_name'], ''], paint: {
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 8, 9, 14, 16], 'circle-color': CONFIG.COLORS.SITE_MARKER,
        'circle-stroke-color': '#ffffff', 'circle-stroke-width': 2.5 } });

      // setupMapInteractions
      map.on('click', (e) => {
        const hit = (layer) => map.getLayer(layer) && map.getLayoutProperty(layer, 'visibility') !== 'none' && map.queryRenderedFeatures(e.point, { layers: [layer] })[0];
        const c = hit('cells-points') || hit('sectors-fill');
        if (c && visibleSite(c)) { handlers.current.onSite?.(c.properties.site_name); return; }
        const im = hit('imada-fill'); if (im) { handlers.current.onImada?.(im.properties.imada_id); return; }
        const d = hit('del-fill'); if (d) { handlers.current.onDeleg?.(d.properties.deleg_id, d.properties.gov_id); return; }
        // regions / districts: a first click opens the part, a click inside the open part opens the governorate
        const pt = hit('part-fill');
        if (pt && pt.properties.pid !== scopeRef.current.part) { handlers.current.onPart?.(pt.properties.pid); return; }
        const g = hit('gov-fill'); if (g) handlers.current.onGov?.(g.properties.gov_id);
      });

      // below regional zoom only flagged sites are drawn: the others must not catch the mouse
      const visibleSite = (f) => map.getZoom() >= 7.5 || f.properties.congested === true || f.properties.hotspot === true;
      const setHover = (src, id) => {
        const h = hoverRef.current;
        if (h.src === src && h.id === id) return;
        if (h.src && h.id != null) map.setFeatureState({ source: h.src, id: h.id }, { hover: false });
        if (src && id != null) map.setFeatureState({ source: src, id }, { hover: true });
        hoverRef.current = { src, id };
      };
      map.on('mousemove', (e) => {
        const layers = ['cells-points', 'imada-fill', 'del-fill', 'part-fill', 'gov-fill'].filter((l) => map.getLayer(l) && map.getLayoutProperty(l, 'visibility') !== 'none');
        const f = map.queryRenderedFeatures(e.point, { layers })
          .find((x) => (x.layer.id === 'cells-points' ? visibleSite(x) : !(x.layer.id === 'part-fill' && x.properties.pid === scopeRef.current.part)));
        map.getCanvas().style.cursor = f ? 'pointer' : '';
        if (!f) { setHover(null, null); popupRef.current.remove(); return; }
        const p = f.properties;
        if (f.layer.id === 'cells-points') {
          setHover(null, null);
          popupRef.current.setLngLat(e.lngLat).setDOMContent(popupNode(p.site_name, p.color, [
            `Delegation: ${p.ville}`,
            `Load: ${formatNumber(p.load)}%`,
            `CQI: ${formatNumber(p.cqi)}`,
            `Status: ${STATUS_TEXT[p.status] || p.status}`,
            Number(p.measured) > 0 ? `Customers below 65: ${p.below} of ${p.measured}` : 'Customers: not evaluated',
          ])).addTo(map);
          return;
        }
        const kind = { 'imada-fill': ['imada', p.imada_id, `Imada · ${p.deleg_name}`], 'del-fill': ['del', p.deleg_id, `Delegation · ${p.gov_name}`],
          'part-fill': ['part', p.pid, p.display_label?.split(' — ')[1] || ''], 'gov-fill': ['gov', p.gov_id, 'Governorate'] }[f.layer.id];
        setHover(kind[0], kind[1]);
        popupRef.current.setLngLat(e.lngLat).setDOMContent(popupNode(p.display_name || p.deleg_name || p.gov_name, p.color,
          Number(p.measured) > 0
            ? [kind[2], ...(Number(p.served) ? [`No measured customer inside: from the nearest site${String(p.served_by).includes(',') ? 's' : ''} covering it (${p.served_by}; ${formatNumber(p.served_km)} km)`] : []), `Below 65: ${formatNumber(p.share)} % (${p.below} of ${p.measured})`, `Mean score: ${formatNumber(p.score, 0)}/100`,
              ...(isNum(p.churn) ? [`Expected churn: ${formatNumber(p.churn, 2)} %`] : []), ...(isNum(p.contacts) ? [`Contacts: ${formatNumber(p.contacts, 0)} per 1,000`] : []),
              ...(isNum(p.tech_share) ? [`Technical contacts: ${formatNumber(p.tech_share, 0)} % of typed`] : []), ...(p.top_typology && p.top_typology !== 'null' ? [`Top typology: ${p.top_typology}`] : []),
              ...(isNum(p.incidents) ? [`Incidents 2026: ${p.incidents} (${p.incidents_major} major or critical)`] : []), 'Click to zoom in']
            : ['Not evaluated: no measured customer, and no measured site within 15 km'])).addTo(map);
      });
      map.on('mouseout', () => { setHover(null, null); popupRef.current.remove(); });
      setProgress(75);
      setReady(true);
    });
    map.on('error', (e) => { if (e?.error?.status !== 404) console.warn('map', e?.error?.message); });
    return () => { popupRef.current?.remove(); map.remove(); mapRef.current = null; };
  }, []);

  // updateMapData: zones
  useEffect(() => {
    if (!ready) return;
    mapRef.current.getSource('gov').setData(govSrc);
    mapRef.current.getSource('del').setData(delSrc);
    mapRef.current.getSource('part').setData(partSrc);
    mapRef.current.getSource('imada').setData(imadaSrc);
    mapRef.current.getSource('imada-lbl').setData(imadaLabels);
  }, [ready, govSrc, delSrc, partSrc, imadaSrc, imadaLabels]);

  // updateMapData: sites
  useEffect(() => {
    if (ready) mapRef.current.getSource('cells').setData(pointsFc(sites));
  }, [ready, sites]);
  // the sectors (azimuth, band) of the clicked site, and of no other
  useEffect(() => {
    if (!ready) return;
    const sel = scope.site ? sites.filter((x) => String(x.id) === scope.site) : [];
    mapRef.current.getSource('sectors').setData(sel.length ? sectorsFc(sel, 1, realSectors) : EMPTY);
  }, [ready, sites, realSectors, scope.site]);


  // loading overlay progress
  useEffect(() => { if (ready && !dataLoading) setProgress(100); else if (ready) setProgress((p) => Math.max(p, 85)); }, [ready, dataLoading]);

  // switchBasemap
  useEffect(() => {
    const src = mapRef.current?.getSource('basemap');
    if (ready && src?.setTiles) {
      src.setTiles(CONFIG.BASEMAPS[basemap].tiles);
      Object.entries(RASTER_PAINT[basemap] || {}).forEach(([k, v]) => mapRef.current.setPaintProperty('basemap-layer', k, v));
    }
  }, [ready, basemap]);

  // rotation: buttons, reset north, slow orbit (stops on any drag / wheel)
  const rotate = (deg) => { const m = mapRef.current; if (m) m.easeTo({ bearing: m.getBearing() + deg, duration: 450 }); };
  const north = () => { setOrbit(false); mapRef.current?.easeTo({ bearing: 0, duration: 600 }); };
  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !orbit) return undefined;
    let raf; let last = performance.now();
    const spin = (now) => {
      const dt = now - last; last = now;
      if (!map.isMoving() || map.isRotating()) map.setBearing(map.getBearing() + dt * 0.006);
      raf = requestAnimationFrame(spin);
    };
    raf = requestAnimationFrame(spin);
    const stop = () => setOrbit(false);
    map.on('dragstart', stop); map.on('wheel', stop);
    return () => { cancelAnimationFrame(raf); map.off('dragstart', stop); map.off('wheel', stop); };
  }, [ready, orbit]);

  // setViewMode
  useEffect(() => {
    if (!ready || !introDone.current) return;
    frameRef.current(500);
  }, [view3d, ready]);

  // scope + setVisualizationMode
  useEffect(() => {
    const map = mapRef.current;
    if (!ready) return;
    const g = scope.gov || '';
    const heat = viz === 'heatmap';
    map.setFilter('del-fill', ['==', ['get', 'gov_id'], g || '__none__']);
    map.setFilter('del-line', ['==', ['get', 'gov_id'], g || '__none__']);
    map.setFilter('gov-sel', ['==', ['get', 'gov_id'], g]);
    map.setFilter('del-sel', ['==', ['get', 'deleg_id'], scope.deleg || '']);
    map.setFilter('sites-selected', ['==', ['get', 'site_name'], scope.site || '']);
    const hov = (on, off) => ['case', ['boolean', ['feature-state', 'hover'], false], on, off];
    // regions / districts replace the governorate colours at country level; the governorates stay clickable under them
    ['part-fill', 'part-line'].forEach((id) => map.setLayoutProperty(id, 'visibility', partOn ? 'visible' : 'none'));
    map.setFilter('part-sel', ['==', ['get', 'pid'], partOn ? scope.part || '' : '']);
    map.setPaintProperty('part-fill', 'fill-opacity', scope.part
      ? ['case', ['==', ['get', 'pid'], scope.part], 0, hov(0.45, 0.3)] : hov(0.65, 0.45));
    map.setPaintProperty('gov-fill', 'fill-opacity', g
      ? ['case', ['==', ['get', 'gov_id'], g], 0, hov(0.35, 0.15)]
      : partOn ? (scope.part ? ['case', ['==', ['get', partKey], scope.part], hov(0.6, 0.45), 0] : 0) : hov(0.65, 0.45));
    // the zone of the clicked site keeps its colour, much more transparent, so its sectors read against it:
    // its imada when the imadas of its delegation are shown, else its delegation
    const inImada = selected?.imada_id && scope.deleg && selected.deleg_id === scope.deleg;
    const zone = inImada ? imadaSrc.features.find((f) => f.properties.imada_id === selected.imada_id)
      : selected?.deleg_id && g ? delSrc.features.find((f) => f.properties.deleg_id === selected.deleg_id) : null;
    map.getSource('site-area').setData(zone ? { type: 'FeatureCollection', features: [{ ...zone, properties: { pale: pale(zone.properties.color) } }] } : EMPTY);
    const chosen = scope.imada ? imadaSrc.features.find((f) => f.properties.imada_id === scope.imada) : null;
    map.getSource('zone-sel').setData(chosen ? { type: 'FeatureCollection', features: [{ ...chosen, properties: { pale: pale(chosen.properties.color) } }] } : EMPTY);
    const fade = (key, id, base) => base; // the pale layer covers the zone when zoomed in
    map.setPaintProperty('del-fill', 'fill-opacity', fade('deleg_id', !inImada && selected?.deleg_id, scope.deleg
      ? ['case', ['==', ['get', 'deleg_id'], scope.deleg], 0, hov(0.5, 0.3)]
      : hov(0.6, 0.4)));
    // imadas of the open delegation
    map.setFilter('imada-fill', ['==', ['get', 'deleg_id'], scope.deleg || '__none__']);
    // imada borders across the open governorate; colours and clicks inside the open delegation
    map.setFilter('imada-line', ['==', ['get', 'gov_id'], g || '__none__']);
    map.setFilter('imada-sel', ['==', ['get', 'imada_id'], scope.imada || '']);
    map.setFilter('imada-inner', ['==', ['get', 'deleg_id'], scope.deleg || '__none__']);
    map.setPaintProperty('imada-fill', 'fill-opacity', fade('imada_id', inImada && selected.imada_id, scope.imada
      ? ['case', ['==', ['get', 'imada_id'], scope.imada], 0.08, hov(0.5, 0.3)] : hov(0.6, 0.42)));
    if (heat) map.moveLayer('cells-heatmap');
    map.setLayoutProperty('cells-heatmap', 'visibility', heat ? 'visible' : 'none');
    ['cells-points', 'cells-labels', 'cells-congested-ring', 'cells-hotspot-pulse', 'sectors-fill', 'sectors-outline', 'sites-selected']
      .forEach((id) => map.setLayoutProperty(id, 'visibility', heat ? 'none' : 'visible'));
  }, [ready, scope.gov, scope.deleg, scope.imada, scope.site, scope.part, partOn, partKey, viz, selected, imadaSrc, delSrc]);

  // camera: an opening flight onto Tunisia, then follow the drill-down
  const frameRef = useRef(() => {});
  frameRef.current = (duration) => {
    const map = mapRef.current;
    if (!map) return;
    // full tilt only on a single site (sectors); zones stay almost flat so they read true
    const pitch = !view3d ? 0 : scope.site ? 45 : scope.imada ? 40 : scope.deleg ? 38 : 35;
    const bearing = map.getBearing(); // keep the user's rotation
    // Zoom is computed as if the map were flat, then the tilt is applied: fitting with the tilt on
    // zooms far out and shows half of Africa.
    const fit = (bb, maxZoom, p = pitch, pad = 40) => {
      const cam = map.cameraForBounds(bb, { padding: pad, bearing: 0 });
      if (!cam) return null;
      const zoom = Math.min(cam.zoom, maxZoom);
      map.easeTo({ center: cam.center, zoom, pitch: p, bearing, duration, essential: true });
      return zoom;
    };
    if (scope.site) {
      const s = siteByName.get(scope.site);
      if (s) { map.flyTo({ center: s.center, zoom: Math.max(map.getZoom(), 13.5), pitch, bearing, duration, essential: true }); return; }
    }
    if (scope.imada) {
      const f = imadaGeo?.features.find((x) => x.properties.imada_id === scope.imada);
      if (f && fit(bounds(f), 14) != null) return;
    }
    if (scope.deleg) {
      const f = delGeo?.features.find((x) => x.properties.deleg_id === scope.deleg);
      if (f && fit(bounds(f), 11.5) != null) return;
    }
    if (scope.gov) {
      const f = govGeo?.features.find((x) => x.properties.gov_id === scope.gov);
      if (f && fit(bounds(f), 9.5) != null) return;
    }
    if (partOn && scope.part) {
      const f = partGeo?.features.find((x) => x.properties[partKey] === scope.part);
      if (f && fit(bounds(f), 8.5, view3d ? 25 : 0) != null) return;
    }
    fit(TUNISIA, 9, view3d ? 25 : 0, 24);
  };
  useEffect(() => {
    if (!ready || dataLoading) return;
    const first = !introDone.current;
    introDone.current = true;
    // the camera was restored for this same selection: stay put
    if (first && restored.current && restored.current.scope === scopeKey.current) return;
    frameRef.current(first ? 1200 : 1400);
  }, [ready, dataLoading, scope.gov, scope.deleg, scope.imada, scope.site, scope.part, partOn, govGeo, delGeo, imadaGeo, partGeo, siteByName]);

  // the side panel opening or closing changes the map width: resize, then re-centre
  useEffect(() => {
    if (!ready || !node.current) return undefined;
    let t; let w = node.current.clientWidth;
    const ro = new ResizeObserver(() => {
      const nw = node.current?.clientWidth;
      if (!nw || Math.abs(nw - w) < 4) return;
      w = nw;
      clearTimeout(t);
      t = setTimeout(() => { mapRef.current?.resize(); frameRef.current(500); }, 120);
    });
    ro.observe(node.current);
    return () => { clearTimeout(t); ro.disconnect(); };
  }, [ready]);

  // map fullscreen (prototype's btn-map-fullscreen)
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return undefined;
    const t = setTimeout(() => { map.resize(); if (introDone.current) frameRef.current(500); }, 320);
    const onKey = (e) => { if (e.key === 'Escape') setFull(false); };
    window.addEventListener('keydown', onKey);
    return () => { clearTimeout(t); window.removeEventListener('keydown', onKey); };
  }, [full]);

  const mDef = METRICS.find((x) => x.id === metric);
  const rankScale = mDef.ranked ? quartiles(scope.deleg ? imadaRows : scope.gov ? delRows : partOn ? partRows : govRows, mDef.field) : null;
  const fmtR = (v) => `${v < 10 ? v.toFixed(1) : Math.round(v)}${mDef.unit || ''}`;
  const zoneLegend = mDef.ranked
    ? (rankScale ? [[`≤ ${fmtR(rankScale[0])}`, 0], [`${fmtR(rankScale[0])} – ${fmtR(rankScale[1])}`, 1], [`${fmtR(rankScale[1])} – ${fmtR(rankScale[2])}`, 2], [`> ${fmtR(rankScale[2])}`, 3]]
        .map(([l, q]) => [RANK_COLOURS[mDef.higherIsBetter ? 3 - q : q], l]).concat([[CONFIG.COLORS.NO_DATA, 'No data']]) : [[CONFIG.COLORS.NO_DATA, 'Not enough zones']])
    : metric === 'share'
    ? Object.values(BUCKETS).map((b) => [b.c, b.label])
    : [...GRID.map((g, i) => [g.c, i === 0 ? '≥ 90' : i === GRID.length - 1 ? '< 50' : `${g.min}–${GRID[i - 1].min}`]), [CONFIG.COLORS.NO_DATA, 'Not evaluated']];
  const loading = !error && (!ready || dataLoading || progress < 100);
  const st = selected ? selected.status : null;

  return (
    <div className={`nv-map nv-netvision${full ? ' is-full' : ''}`}>
      <div ref={node} className="nv-map-canvas" />
      {error && <div className="nv-map-error"><span className="icon">map</span>The map needs WebGL: {error}. Use the table view.</div>}

      <div className="nv-map-controls">
        <div className="nv-seg" role="group" aria-label="Colour zones by">
          {METRICS.filter((m) => MAIN_METRICS.includes(m.id)).map((m) => <button key={m.id} type="button" className={metric === m.id ? 'on' : ''} onClick={() => onMetric(m.id)}>{m.label}</button>)}
          <LayerMenu items={METRICS.filter((m) => !MAIN_METRICS.includes(m.id))} value={metric} onPick={onMetric} />
        </div>
        <div className="d-flex gap-2">
          <div className="nv-seg" role="group" aria-label="Visualization">
            <button type="button" className={viz === 'sectors' ? 'on' : ''} onClick={() => setViz('sectors')} title="Sites and sectors"><span className="icon" style={{ fontSize: 16 }}>cell_tower</span></button>
            <button type="button" className={viz === 'heatmap' ? 'on' : ''} onClick={() => setViz('heatmap')} title="Load heatmap"><span className="icon" style={{ fontSize: 16 }}>blur_on</span></button>
          </div>
          <div className="nv-seg" role="group" aria-label="View">
            <button type="button" className={view3d ? 'on' : ''} onClick={() => setView3d(true)}>3D</button>
            <button type="button" className={!view3d ? 'on' : ''} onClick={() => setView3d(false)}>2D</button>
          </div>
          <div className="nv-seg" role="group" aria-label="Basemap">
            {Object.entries(CONFIG.BASEMAPS).map(([k, b]) => <button key={k} type="button" className={basemap === k ? 'on' : ''} onClick={() => setBasemap(k)}>{b.label}</button>)}
          </div>
        </div>
      </div>

      <div className="nv-rotate" role="group" aria-label="Rotate">
        <button type="button" onClick={() => setFull((v) => !v)} title={full ? 'Exit fullscreen (Esc)' : 'Fullscreen map'}><span className="icon">{full ? 'close_fullscreen' : 'open_in_full'}</span></button>
        <button type="button" onClick={() => rotate(-30)} title="Rotate left (or right-click and drag)"><span className="icon">rotate_left</span></button>
        <button type="button" onClick={() => rotate(30)} title="Rotate right (or right-click and drag)"><span className="icon">rotate_right</span></button>
        <button type="button" className={orbit ? 'on' : ''} onClick={() => setOrbit((v) => !v)} title="Orbit around"><span className="icon">3d_rotation</span></button>
        <button type="button" onClick={north} title="Reset north"><span className="icon">navigation</span></button>
      </div>

      <div className="nv-map-legend">
        <button type="button" className="nv-legend-head" onClick={() => setLegendOpen((v) => !v)}>
          <span className="caption">{mDef.ranked ? `${mDef.title} · quartiles` : metric === 'share' ? 'Measured customers below 65' : `Mean ${mDef.label} score`}</span>
          <span className="icon" style={{ fontSize: 16 }}>{legendOpen ? 'expand_more' : 'expand_less'}</span>
        </button>
        {legendOpen && (
          <>
            {zoneLegend.map(([c, l]) => <span key={l}><i style={{ background: c }} />{l}</span>)}
            <div className="caption mt-2 mb-1">Sites: network load</div>
            <div className="nv-load-bar" />
            <div className="nv-load-labels"><span>0 %</span><span>50 %</span><span>100 %</span></div>
            <span><i className="nv-congested" />Congested (PRB load &gt; 80 %)</span>
            <span><i style={{ background: CONFIG.COLORS.HIGH_LOAD }} />Degraded load (78–80 %)</span>
            <span><i style={{ background: CONFIG.COLORS.CQI_POOR }} />Poor CQI (&lt; 7)</span>
            <span className="caption">Thresholds: Orange KPI dictionary (4G)</span>
            <span><i className="nv-hotspot" />Site ≥ 35 % below 65</span>
          </>
        )}
      </div>

      <div className={`cell-info-panel${selected ? '' : ' hidden'}`}>
        {selected && (
          <>
            <div className="cell-info-header">
              <h4>{selected.id}</h4>
              <button type="button" className="cell-info-close" onClick={onClearSite} aria-label="Close"><span className="material-symbols-outlined">close</span></button>
            </div>
            <div className="cell-info-status-bar">
              <span className={`cell-status ${STATUS_CLASS[st]}`}>{STATUS_TEXT[st]}</span>
              <span className="cell-health">4G sectors: {sectorsOf(selected, realSectors).length}{sectorsOf(selected, realSectors)[0]?.assumed ? ' (assumed)' : ''}</span>
            </div>
            <div className="cell-info-body">
              <div className="site-info-section">
                <div className="site-info-row"><span>Delegation</span><span>{selected.ville || '–'}</span></div>
                <div className="site-info-row"><span>Location</span><span>{selected.latitude.toFixed(5)}, {selected.longitude.toFixed(5)}</span></div>
                <div className="site-info-row"><span>Avg Load</span><span>{formatNumber(selected.prb_load)}%</span></div>
                <div className="site-info-row"><span>Avg CQI</span><span className={isNum(selected.cqi) && selected.cqi < CONFIG.CQI_THRESHOLD ? 'text-danger' : ''}>{formatNumber(selected.cqi)}</span></div>
                <div className="site-info-row"><span>Throughput</span><span>{formatThroughput(selected.throughput_kbps)}</span></div>
                <div className="site-info-row"><span>Active users</span><span>{selected.active_users ?? 'N/A'}</span></div>
                <div className="site-info-row"><span>Band · Tilt</span><span>B{selected.band ?? '–'} · {selected.tilt ?? '–'}°</span></div>
              </div>
              <div className="site-info-section">
                <div className="site-info-row"><span>Customers below 65</span><span className={selected.hotspot ? 'text-danger' : ''}>{selected.measured ? `${selected.below_65} of ${selected.measured}` : 'n.e.'}</span></div>
                <div className="site-info-row"><span>Mean score</span><span>{formatNumber(selected.mean_score, 0)}/100</span></div>
                {isNum(selected.incidents) && <div className="site-info-row"><span>Incidents 2026</span><span className={selected.incidents_major ? 'text-danger' : ''}>{selected.incidents} · {selected.incidents_major} major</span></div>}
              </div>
              <div className="site-antennas">
                {sectorsOf(selected, realSectors).map((sec, k) => (
                  <div key={`${sec.azimuth}-${sec.band}-${k}`} className="antenna-header">
                    <span className="material-symbols-outlined">cell_tower</span>
                    <div className="antenna-title">
                      <div>S{k + 1} • Band {sec.band ?? '–'}{sec.cells > 1 ? ` · ${sec.cells} cells` : ''}</div>
                      <div className="antenna-sub">Azimuth {sec.azimuth}°{sec.tilt != null ? ` · tilt ${sec.tilt}°` : ''} · {calculateCellRadius(sec.band)} m{sec.assumed ? ' · assumed' : ''}</div>
                    </div>
                  </div>
                ))}
              </div>
              <Link href={`/priorities?site=${encodeURIComponent(selected.id)}&tab=twin`} className="nv-twin-link">
                <span className="material-symbols-outlined">model_training</span> Simulate fixes (digital twin)
              </Link>
            </div>
          </>
        )}
      </div>

      <div className={`loading-overlay sk-mapover${loading ? '' : ' hidden'}`} aria-busy={loading}>
        <MapSkeleton />
      </div>
    </div>
  );
}
