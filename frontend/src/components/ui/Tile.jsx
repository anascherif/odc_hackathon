import { grid, isNum, pct } from '@/lib/format';
import { Tag } from './Chips';

/** A score read as a figure: the number, its grid level as a tick, and where it sits on 0–100 against the 65 line. */
export function Ring({ value, sub = '/100' }) {
  const g = grid(value);
  const v = isNum(value) ? Math.max(0, Math.min(100, value)) : 0;
  return (
    <div className="nv-score" style={{ '--c': g.c }}>
      <div className="nv-score-num"><b>{isNum(value) ? Math.round(value) : 'n.e.'}</b>{isNum(value) && <small>{sub}</small>}</div>
      <div className="nv-score-lvl">{g.label}</div>
      <div className="nv-score-bar" aria-hidden="true"><span style={{ width: `${v}%` }} /><i /></div>
    </div>
  );
}

export default function Tile({ label, value, share, delta, coverage, proxy, note }) {
  const g = grid(value);
  return (
    <div className="nv-tile" style={{ '--c': g.c }}>
      <Ring value={value} />
      <div className="meta">
        <div className="label">{label}{proxy && <Tag>proxy</Tag>}</div>
        <div className="nv-ink" style={{ '--c': g.c, fontWeight: 600, fontSize: 13 }}>{g.label}</div>
        {delta != null && <div className={`delta ${delta < 0 ? 'down' : 'up'}`} title="Change against the previous period">{delta > 0 ? '▲ +' : '▼ '}{Math.abs(delta).toFixed(1)} pts</div>}
        {share != null && <div className="caption" style={{ color: 'var(--text-2)' }}>{pct(share)} below 65</div>}
        {coverage != null && <div className="caption">Coverage {pct(coverage, 0)}</div>}
        {note && <div className="caption">{note}</div>}
      </div>
    </div>
  );
}
