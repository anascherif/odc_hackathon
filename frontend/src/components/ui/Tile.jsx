import { grid, pct, trend } from '@/lib/format';
import { ScoreChip, Tag } from './Chips';

export default function Tile({ label, value, share, delta, coverage, proxy, note }) {
  const g = grid(value);
  return (
    <div className="nv-tile" style={{ borderTopColor: g.bg }}>
      <div className="d-flex justify-content-between align-items-center mb-1">
        <strong>{label}</strong>
        {proxy && <Tag>proxy</Tag>}
      </div>
      <div className="fig">{value == null ? 'n.e.' : Math.round(value)}<small>/100</small></div>
      <div className="d-flex gap-2 align-items-center my-1">
        <ScoreChip value={value} label />
        {delta != null && <span className="mono" title="Change against the previous period">{trend(delta)}</span>}
      </div>
      {share != null && <div>{pct(share)} below 65</div>}
      {coverage != null && <div className="caption">Coverage {pct(coverage)} of customers measured</div>}
      {note && <div className="caption">{note}</div>}
    </div>
  );
}
