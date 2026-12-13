/**
 * A change against a reference period, as a tinted pill with its arrow (the KPI-card delta every
 * dashboard reference on 21st agrees on). `up`: which way is good, so a rising "below 65" reads bad.
 */
export default function DeltaPill({ v, unit = 'pts', up = 'good', digits = 1, title = 'Against the previous period', note }) {
  if (v == null || Number.isNaN(v)) return null;
  const r = Number(v.toFixed(digits));
  const tone = r === 0 ? 'flat' : (r > 0) === (up === 'good') ? 'good' : 'bad';
  const d = r === 0 ? 'M3 8h10M9.5 4.5 13 8l-3.5 3.5' : r > 0 ? 'M8 13V3M4 7l4-4 4 4' : 'M8 3v10M4 9l4 4 4-4';
  return (
    <span className={`nv-dpill ${tone}`} title={title}>
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d={d} /></svg>
      <span className="sr-only">{r > 0 ? 'up' : r < 0 ? 'down' : 'unchanged'} </span>
      {r > 0 ? '+' : r < 0 ? '−' : ''}{Math.abs(r).toFixed(digits)}{unit && <small>{unit}</small>}
      {note && <span className="nv-dpill-note">{note}</span>}
    </span>
  );
}
