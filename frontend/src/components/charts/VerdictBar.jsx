import { VERDICTS } from '@/lib/format';

/**
 * Split of impacted customers by probable verdict, as one stacked bar with direct labels.
 * hot / onHover link a segment to whatever lists the same verdict; onPick opens it.
 */
export default function VerdictBar({ rows, hot, onHover, onPick }) {
  const total = rows.reduce((s, r) => s + r.n, 0);
  if (!total) return <p className="caption">No customer below 65 here.</p>;
  return (
    <>
      <div className={`nv-stack${hot ? ' has-hot' : ''}`} role={onPick ? 'group' : 'img'} aria-label={rows.map((r) => `${VERDICTS[r.verdict]?.label}: ${r.n}`).join(', ')}
        onMouseLeave={onHover ? () => onHover(null) : undefined}>
        {rows.map((r) => {
          const style = { width: `${(100 * r.n) / total}%`, background: VERDICTS[r.verdict]?.c };
          const title = `${VERDICTS[r.verdict]?.label}: ${r.n} (${r.share} %)`;
          const text = r.share >= 12 ? `${Math.round(r.share)} %` : '';
          const cls = hot === r.verdict ? 'hot' : '';
          const canPick = onPick && r.verdict !== 'undetermined';
          return canPick ? (
            <button key={r.verdict} type="button" className={cls} style={style} title={title} aria-label={title}
              onMouseEnter={() => onHover?.(r.verdict)} onFocus={() => onHover?.(r.verdict)} onClick={() => onPick(r.verdict)}>{text}</button>
          ) : (
            <div key={r.verdict} className={cls} style={style} title={title} onMouseEnter={() => onHover?.(r.verdict)}>{text}</div>
          );
        })}
      </div>
      <div className="nv-legend">
        {rows.map((r) => (
          <span key={r.verdict}><span className="nv-dot" style={{ background: VERDICTS[r.verdict]?.c }} />{VERDICTS[r.verdict]?.label} <strong>{r.n}</strong> <span className="caption">· {VERDICTS[r.verdict]?.owner}</span></span>
        ))}
      </div>
    </>
  );
}
