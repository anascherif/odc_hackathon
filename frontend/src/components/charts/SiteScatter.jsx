import { memo, useEffect, useMemo, useRef, useState } from 'react';
import { useTheme } from '@/state/theme';
import { num } from '@/lib/format';

/**
 * Is it the network? One point per site (at least 3 measured customers), drawn the castvalue way:
 * dashed grid both ways, same-size solid points coloured by group, a glass tooltip. Network score (x) against
 * the share of the site's measured customers below 65 (y); the two darker dashed lines are the thresholds.
 * Plain SVG: the ~1,400 points are drawn once (memoised); hovering a row or a point only moves the ring and the tip.
 * hot: a site lit from outside (a table row). region: one group kept, the others dimmed.
 */
export const QUAD = {
  red_angry: { label: 'Weak network, unhappy customers', short: 'Weak · unhappy', c: '#e5484d', read: 'A network fix should help.' },
  green_angry: { label: 'Network fine, customers still unhappy', short: 'Fine · unhappy', c: '#ff7900', read: 'Look at devices and offers, not the radio.' },
  red_calm: { label: 'Weak network, customers content', short: 'Weak · content', c: '#7c5cff', read: 'Watch: the network may catch up with them.' },
  green_calm: { label: 'Network fine, customers content', short: 'Fine · content', c: '#a1a1aa', read: 'Nothing to do.' },
};
const ORDER = ['green_calm', 'red_calm', 'green_angry', 'red_angry']; // the calm cloud underneath, the unhappy on top
const M = { l: 46, r: 14, t: 10, b: 44 };

function useWidth() {
  const ref = useRef(null);
  const [w, setW] = useState(0);
  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    const ro = new ResizeObserver(([e]) => setW(Math.round(e.contentRect.width)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

/** The points, drawn once per data / width / group kept. */
const Points = memo(function Points({ pts, x, y, region }) {
  return pts.map((p, i) => (
    <circle key={p.site_code} data-i={i} cx={x(p.qos)} cy={y(p.pain)} r={3.9} fill={QUAD[p.quadrant].c}
      fillOpacity={region && region !== p.quadrant ? 0.12 : p.quadrant === 'green_calm' ? 0.35 : 0.85} />
  ));
});

function SiteScatter({ data, onPoint, hot, region, height = 330 }) {
  const { c } = useTheme();
  const [ref, W] = useWidth();
  const [tip, setTip] = useState(null);
  const { qos_green: xT, pain_angry: yT } = data.thresholds;
  // the calm cloud first so the unhappy sites are drawn on top
  const pts = useMemo(() => ORDER.flatMap((q) => data.points.filter((p) => p.quadrant === q)), [data]);
  const lo = useMemo(() => Math.min(xT - 5, Math.floor(Math.min(...data.points.map((p) => p.qos)) / 5) * 5), [data, xT]);
  const hi = useMemo(() => Math.max(30, Math.ceil(Math.max(...data.points.map((p) => p.pain)) / 15) * 15), [data]);
  const iw = Math.max(0, W - M.l - M.r); const ih = height - M.t - M.b;
  const x = useMemo(() => (v) => M.l + ((v - lo) / (100 - lo)) * iw, [lo, iw]);
  const y = useMemo(() => (v) => M.t + ih - (v / hi) * ih, [hi, ih]);
  const xTicks = Array.from({ length: Math.round((100 - lo) / 5) + 1 }, (_, i) => lo + 5 * i);
  const yTicks = Array.from({ length: Math.round(hi / 15) + 1 }, (_, i) => 15 * i);
  const lit = hot ? data.points.find((p) => p.site_code === hot) : null;
  const at = (e) => { const i = e.target?.dataset?.i; return i == null ? null : pts[Number(i)]; };
  const shown = tip || lit;

  return (
    <div className="cvx-scatter" ref={ref} style={{ height, position: 'relative' }}>
      {W > 0 && (
        <svg width={W} height={height} role="img" aria-label={`${data.points.length} sites: network score against the share of customers below 65`}>
          {xTicks.map((t) => <line key={`x${t}`} x1={x(t)} x2={x(t)} y1={M.t} y2={M.t + ih} stroke={c.line} strokeDasharray="3 3" />)}
          {yTicks.map((t) => <line key={`y${t}`} x1={M.l} x2={M.l + iw} y1={y(t)} y2={y(t)} stroke={c.line} strokeDasharray="3 3" />)}
          <line x1={x(xT)} x2={x(xT)} y1={M.t} y2={M.t + ih} stroke={c.ref} strokeDasharray="5 4" />
          <line x1={M.l} x2={M.l + iw} y1={y(yT)} y2={y(yT)} stroke={c.ref} strokeDasharray="5 4" />
          {xTicks.map((t) => <text key={`xt${t}`} x={x(t)} y={M.t + ih + 18} textAnchor="middle" fontSize="12.5" fill={c.label}>{t}</text>)}
          {yTicks.map((t) => <text key={`yt${t}`} x={M.l - 8} y={y(t) + 4} textAnchor="end" fontSize="12.5" fill={c.label}>{t}%</text>)}
          <text x={M.l + iw / 2} y={height - 4} textAnchor="middle" fontSize="12.5" fill={c.label}>Network score of the site</text>
          <g style={{ cursor: 'pointer' }} onMouseMove={(e) => { const p = at(e); if (p !== tip) setTip(p); }} onMouseLeave={() => setTip(null)}
            onClick={(e) => { const p = at(e); if (p) onPoint?.(p); }}>
            <Points pts={pts} x={x} y={y} region={region} />
          </g>
          {shown && <circle cx={x(shown.qos)} cy={y(shown.pain)} r={7} fill={QUAD[shown.quadrant].c} stroke={c.label} strokeWidth={2} pointerEvents="none" />}
        </svg>
      )}
      {shown && W > 0 && (
        <div className="dashboard-chart-tooltip cvx-scatter-tip" style={{ left: Math.min(x(shown.qos) + 12, W - 240), top: Math.max(0, y(shown.pain) - 20) }}>
          <strong>{shown.site_code}{shown.gouvernorat ? ` · ${shown.gouvernorat}` : ''}</strong>
          <span style={{ color: QUAD[shown.quadrant].c }}><i style={{ backgroundColor: QUAD[shown.quadrant].c }} />{QUAD[shown.quadrant].short}</span>
          <span>Network score <b>{shown.qos.toFixed(1)}/100</b></span>
          <span>Below 65 <b>{shown.pain.toFixed(1)} % · {num(shown.below_65)} of {num(shown.measured)}</b></span>
        </div>
      )}
    </div>
  );
}

export default memo(SiteScatter);
