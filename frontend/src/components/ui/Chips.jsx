import { BUCKETS, VERDICTS, grid, isNum } from '@/lib/format';

export function ScoreChip({ value, state, label = false, title }) {
  if (state === 'partial') {
    return <span className="nv-chip partial" title={title || 'Partial: QoE not measured, excluded from averages'}>{isNum(value) ? Math.round(value) : ''} <span className="lbl">partial</span></span>;
  }
  const g = grid(state === 'not_evaluated' ? null : value);
  const ne = !isNum(value) || state === 'not_evaluated';
  return (
    <span className="nv-chip" style={{ background: g.bg, color: g.fg }} title={title || g.label}>
      {ne ? 'n.e.' : Math.round(value)}
      {label && !ne && <span className="lbl">{g.label}</span>}
    </span>
  );
}

export function BucketChip({ bucket, share }) {
  const b = BUCKETS[bucket] || BUCKETS.ne;
  return <span className="nv-chip" style={{ background: b.bg, color: b.fg }} title={`Share of measured customers below 65: ${b.label}`}>{isNum(share) ? `${share.toFixed(1)} %` : 'n.e.'}</span>;
}

export function VerdictChip({ verdict, probable = true }) {
  const v = VERDICTS[verdict] || VERDICTS.undetermined;
  return <span className="nv-chip" style={{ background: v.bg, color: '#000' }}>{probable && verdict !== 'undetermined' ? 'Probable ' : ''}{v.label.toLowerCase()}</span>;
}

export function Dot({ colour }) {
  return <span className="nv-dot" style={{ background: colour }} />;
}

export function Tag({ children, ok }) {
  return <span className={`nv-tag${ok ? ' ok' : ''}`}>{children}</span>;
}
