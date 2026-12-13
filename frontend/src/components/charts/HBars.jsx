/** Horizontal bars with direct labels; axis starts at zero. */
export default function HBars({ rows, max, format = (v) => v, colour = '#000' }) {
  const top = max ?? Math.max(1, ...rows.map((r) => r.value));
  return (
    <div>
      {rows.map((r) => (
        <div key={r.label} className="nv-hbar">
          <span className="text-truncate" title={r.label}>{r.label}</span>
          <div className="track"><div className="fill" style={{ width: `${(100 * r.value) / top}%`, background: r.colour || colour }} /></div>
          <span className="num">{format(r.value)}</span>
        </div>
      ))}
    </div>
  );
}
