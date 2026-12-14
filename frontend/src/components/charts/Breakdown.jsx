import { num } from '@/lib/format';

/**
 * Parts of one whole: a single segmented bar, then one row per part (dot, name, count, share).
 * rows: [{ key, label, value, tone }] where tone is 'accent' | 'ink' | 'quiet' (colours follow the theme in CSS).
 */
export default function Breakdown({ rows, format = num, label }) {
  const total = rows.reduce((s, r) => s + (r.value || 0), 0) || 1;
  const share = (v) => Math.round((100 * v) / total);
  return (
    <div className="nv-brk">
      <div className="nv-brk-bar" role="img" aria-label={label || rows.map((r) => `${r.label} ${share(r.value)} %`).join(', ')}>
        {rows.filter((r) => r.value > 0).map((r) => <i key={r.key} className={`t-${r.tone || 'quiet'}`} style={{ flexGrow: r.value }} />)}
      </div>
      <ul className="nv-brk-rows">
        {rows.map((r) => (
          <li key={r.key}>
            <span className={`nv-brk-dot t-${r.tone || 'quiet'}`} aria-hidden="true" />
            <span className="lbl">{r.label}</span>
            <strong className="num">{format(r.value)}</strong>
            <span className="pct num">{share(r.value)} %</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
