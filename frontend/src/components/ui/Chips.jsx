import { BUCKETS, VERDICTS, grid, isNum } from '@/lib/format';
import Glyph from '@/components/ui/Glyph';

export function ScoreChip({ value, state, label = false, title }) {
  if (state === 'partial') {
    return <span className="nv-chip partial" title={title || 'Partial: QoE not measured, excluded from averages'}>{isNum(value) ? Math.round(value) : ''}<span className="lbl">partial</span></span>;
  }
  const ne = !isNum(value) || state === 'not_evaluated';
  const g = grid(ne ? null : value);
  return (
    <span className="nv-chip" style={{ '--c': g.c }} title={title || g.label}>
      {ne ? 'n.e.' : Math.round(value)}
      {label && !ne && <span className="lbl">{g.label}</span>}
    </span>
  );
}

export function BucketChip({ bucket, share }) {
  const b = BUCKETS[bucket] || BUCKETS.ne;
  return <span className="nv-chip" style={{ '--c': b.c }} title={`Share of measured customers below 65: ${b.label}`}>{isNum(share) ? `${share.toFixed(1)} %` : 'n.e.'}</span>;
}

export function VerdictChip({ verdict, probable = false }) {
  if (!verdict) return <span className="caption" title="No verdict: QoE not measured or above 65">—</span>;
  const v = VERDICTS[verdict] || VERDICTS.undetermined;
  return (
    <span className="nv-chip" style={{ '--c': v.c }} title={verdict === 'undetermined' ? 'Not enough evidence' : `Probable ${v.label.toLowerCase()} issue`}>
      <Glyph name={VERDICTS[verdict] ? verdict : 'undetermined'} size={14} stroke={1.8} />{probable && verdict !== 'undetermined' ? 'Probable ' : ''}{probable ? v.label.toLowerCase() : v.label}
    </span>
  );
}

export function Dot({ colour }) {
  return <span className="nv-dot" style={{ background: colour }} />;
}

export function Tag({ children, ok, warn }) {
  return <span className={`nv-tag${ok ? ' ok' : ''}${warn ? ' warn' : ''}`}>{children}</span>;
}
