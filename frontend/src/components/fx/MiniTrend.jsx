/**
 * A small line for a KPI card: real values only, no axis. Neutral ink; the last point carries the tone
 * (`up`: which way is good) so the card says "getting worse" without painting the whole line red.
 */
export default function MiniTrend({ values, up = 'good', w = 104, h = 34, label }) {
  const v = (values || []).filter((x) => x != null && !Number.isNaN(x));
  if (v.length < 3) return null;
  const lo = Math.min(...v); const hi = Math.max(...v); const span = Math.max(hi - lo, 1e-9);
  const X = (i) => 2 + (i * (w - 6)) / (v.length - 1);
  const Y = (x) => h - 4 - ((x - lo) / span) * (h - 8);
  const d = v.map((x, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)},${Y(x).toFixed(1)}`).join('');
  const diff = v[v.length - 1] - v[0];
  const tone = Math.abs(diff) < 1e-9 ? 'flat' : (diff > 0) === (up === 'good') ? 'good' : 'bad';
  return (
    <svg className={`nv-mtrend ${tone}`} width={w} height={h} viewBox={`0 0 ${w} ${h}`} role="img" aria-label={label}>
      <path className="a" d={`${d}L${X(v.length - 1)},${h}L${X(0)},${h}Z`} />
      <path className="l" d={d} />
      <circle className="e" cx={X(v.length - 1)} cy={Y(v[v.length - 1])} r="2.75" />
    </svg>
  );
}
