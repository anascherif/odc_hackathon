import { grid, isNum, pct } from '@/lib/format';
import { Tag } from './Chips';

export function Ring({ value, size = 88, stroke = 8, sub = '/100' }) {
  const g = grid(value);
  const r = (size - stroke) / 2;
  const len = 2 * Math.PI * r;
  const v = isNum(value) ? Math.max(0, Math.min(100, value)) : 0;
  return (
    <div className="nv-ring" style={{ width: size, height: size }}>
      <svg width={size} height={size} aria-hidden="true">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" style={{ stroke: 'var(--line-2)' }} strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={g.c} strokeWidth={stroke} strokeLinecap="round"
          strokeDasharray={`${(len * v) / 100} ${len}`} style={{ transition: 'stroke-dasharray .6s ease' }} />
      </svg>
      <div className="v"><div><b>{isNum(value) ? Math.round(value) : '—'}</b><small>{isNum(value) ? sub : 'n.e.'}</small></div></div>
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
