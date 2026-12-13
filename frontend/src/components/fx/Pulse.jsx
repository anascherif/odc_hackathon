import { useId, useMemo } from 'react';
import { motion, useReducedMotion } from 'motion/react';

/**
 * The product's signature: the national score as a pulse line, week by week, ending on a live dot.
 * Real data, no axes: it shows the shape of the year at a glance; the timeline below gives the numbers.
 */
export default function Pulse({ values, height = 64, label }) {
  const id = useId().replace(/:/g, '');
  const still = useReducedMotion();
  const pts = values.filter((v) => v != null);
  const geo = useMemo(() => {
    if (pts.length < 2) return null;
    const w = 600; const pad = 6;
    // at least 10 points of height: a 4-point year should look like 4 points, not a crisis
    const mid = (Math.min(...pts) + Math.max(...pts)) / 2; const half = Math.max((Math.max(...pts) - Math.min(...pts)) / 2, 5);
    const lo = mid - half; const span = 2 * half;
    const xy = pts.map((v, i) => [(i / (pts.length - 1)) * w, pad + (1 - (v - lo) / span) * (height - pad * 2)]);
    // Catmull-Rom to cubic Bézier: a smooth line that still passes through every week
    let d = `M${xy[0][0]},${xy[0][1]}`;
    for (let i = 0; i < xy.length - 1; i += 1) {
      const [p0, p1, p2, p3] = [xy[i - 1] || xy[i], xy[i], xy[i + 1], xy[i + 2] || xy[i + 1]];
      d += ` C${p1[0] + (p2[0] - p0[0]) / 6},${p1[1] + (p2[1] - p0[1]) / 6} ${p2[0] - (p3[0] - p1[0]) / 6},${p2[1] - (p3[1] - p1[1]) / 6} ${p2[0]},${p2[1]}`;
    }
    const lo3 = xy.reduce((m, p, i) => (p[1] > xy[m][1] ? i : m), 0);
    return { w, d, end: xy[xy.length - 1], low: xy[lo3], area: `${d} L${w},${height} L0,${height} Z` };
  }, [pts.join(','), height]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!geo) return null;
  const ease = [0.22, 1, 0.36, 1];
  return (
    <div className="nv-pulse-line" role="img" aria-label={label}>
      <svg viewBox={`0 0 ${geo.w} ${height}`} preserveAspectRatio="none" width="100%" height={height}>
        <defs>
          <linearGradient id={`f${id}`} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor="#ff7900" stopOpacity=".22" />
            <stop offset="1" stopColor="#ff7900" stopOpacity="0" />
          </linearGradient>
          <linearGradient id={`s${id}`} x1="0" x2="1" y1="0" y2="0">
            <stop offset="0" stopColor="#ff7900" stopOpacity=".15" />
            <stop offset=".7" stopColor="#ff7900" stopOpacity=".8" />
            <stop offset="1" stopColor="#ff9a3d" />
          </linearGradient>
        </defs>
        <motion.path d={geo.area} fill={`url(#f${id})`} initial={still ? false : { opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 1, delay: 0.9 }} />
        <motion.path d={geo.d} fill="none" stroke={`url(#s${id})`} strokeWidth="2" vectorEffect="non-scaling-stroke" strokeLinecap="round"
          initial={still ? false : { pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.6, ease }} />
      </svg>
      {/* the dot is HTML so it stays round whatever the line's aspect ratio */}
      <motion.span className="nv-pulse-dot" style={{ left: '100%', top: `${(geo.end[1] / height) * 100}%` }}
        initial={still ? false : { scale: 0 }} animate={{ scale: 1 }} transition={{ delay: 1.5, type: 'spring', stiffness: 400, damping: 18 }} />
    </div>
  );
}
