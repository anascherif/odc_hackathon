import { VERDICTS } from '@/lib/format';

/** Split of impacted customers by probable verdict, as one stacked bar with direct labels. */
export default function VerdictBar({ rows }) {
  const total = rows.reduce((s, r) => s + r.n, 0);
  if (!total) return <p className="caption">No customer below 65 here.</p>;
  return (
    <>
      <div className="nv-stack" role="img" aria-label={rows.map((r) => `${VERDICTS[r.verdict]?.label}: ${r.n}`).join(', ')}>
        {rows.map((r) => (
          <div key={r.verdict} style={{ width: `${(100 * r.n) / total}%`, background: VERDICTS[r.verdict]?.bg }} title={`${VERDICTS[r.verdict]?.label}: ${r.n} (${r.share} %)`}>
            {r.share >= 12 ? `${Math.round(r.share)} %` : ''}
          </div>
        ))}
      </div>
      <div className="d-flex flex-wrap gap-3 mt-2">
        {rows.map((r) => (
          <span key={r.verdict}><span className="nv-dot" style={{ background: VERDICTS[r.verdict]?.bg }} />{VERDICTS[r.verdict]?.label} <strong>{r.n}</strong> <span className="caption">({VERDICTS[r.verdict]?.owner})</span></span>
        ))}
      </div>
    </>
  );
}
