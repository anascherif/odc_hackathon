const MON = (m) => new Date(`${m}-01T00:00:00`).toLocaleDateString('en-GB', { month: 'short' });

/**
 * Inline month-by-month sparkline with the change between the last two complete months
 * (21st "Stat Card" pattern: figure, sparkline, good/bad delta). The newest month may still be running:
 * it is drawn dashed and left out of the change. `up`: which way is good.
 */
export default function Spark({ series, up = 'bad', w = 112, h = 30 }) {
  if (!series || series.length < 3) return null;
  const vals = series.map((r) => r.n);
  const lo = Math.min(...vals); const hi = Math.max(...vals); const span = Math.max(1, hi - lo);
  const X = (i) => 2 + (i * (w - 4)) / (series.length - 1);
  const Y = (v) => h - 3 - ((v - lo) / span) * (h - 6);
  const pts = series.map((r, i) => [X(i), Y(r.n)]);
  const done = pts.slice(0, -1);
  const line = (p) => p.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)},${y.toFixed(1)}`).join('');
  const [a, b] = [series[series.length - 3], series[series.length - 2]];
  const diff = b.n - a.n;
  const rel = a.n >= 20 ? (100 * diff) / a.n : null; // on a small base a percentage shouts: show the count
  const tone = Math.abs(diff) === 0 ? 'flat' : (diff > 0) === (up === 'good') ? 'good' : 'bad';
  const last = done[done.length - 1];
  return (
    <div className="nv-spark">
      <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} role="img" aria-label={`By month: ${series.map((r) => `${MON(r.month)} ${r.n}`).join(', ')}`}>
        <path d={`${line(done)}L${last[0]},${h}L${done[0][0]},${h}Z`} className="area" />
        <path d={line(done)} className="ln" />
        <path d={line(pts.slice(-2))} className="ln run" />
        <circle cx={last[0]} cy={last[1]} r="2.6" className="dot" />
        {pts.map(([x], i) => (
          <rect key={series[i].month} x={x - (w / series.length) / 2} y="0" width={w / series.length} height={h} fill="transparent">
            <title>{`${MON(series[i].month)}: ${series[i].n}${i === pts.length - 1 ? ' (may still be running)' : ''}`}</title>
          </rect>
        ))}
      </svg>
      <span className={`nv-spark-d ${tone}`}>
        <span className="icon" aria-hidden="true">{tone === 'flat' ? 'trending_flat' : diff > 0 ? 'arrow_upward' : 'arrow_downward'}</span>
        {rel == null ? `${Math.abs(diff)}` : `${Math.abs(rel).toFixed(0)} %`}<span className="caption">{MON(b.month)} vs {MON(a.month)}</span>
      </span>
    </div>
  );
}
