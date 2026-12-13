/** Horizontal bars with direct labels; axis starts at zero. */
export default function HBars({ rows, max, format = (v) => v, labelWidth }) {
  const top = max ?? Math.max(1, ...rows.map((r) => r.value));
  return (
    <div>
      {rows.map((r) => (
        <div key={r.label} className="nv-hbar" style={labelWidth ? { gridTemplateColumns: `${labelWidth}px 1fr 54px` } : undefined}>
          <span className="text-truncate" title={r.label} style={{ color: 'var(--text-2)' }}>{r.label}</span>
          <div className="track"><div className="fill" style={{ width: `${(100 * r.value) / top}%`, ...(r.colour ? { background: r.colour } : {}) }} /></div>
          <strong className="num">{format(r.value)}</strong>
        </div>
      ))}
    </div>
  );
}
