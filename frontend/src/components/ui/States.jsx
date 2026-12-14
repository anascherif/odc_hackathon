import Glyph, { GLYPHS } from '@/components/ui/Glyph';
import { BlockSkeleton } from '@/components/ui/Skeleton';

/**
 * Empty state. Compact by default (one line). With a title it becomes the 21st "Interactive Empty State":
 * a fan of three icon tiles that opens under the pointer, one line of why, and the one action that fills it.
 */
export function Empty({ children, icon = 'info', icons, title, action }) {
  if (!title) return <div className="nv-empty"><span className="icon">{icon}</span><span>{children}</span></div>;
  const fan = icons || [icon, icon, icon];
  return (
    <div className="nv-empty rich">
      <div className="nv-empty-fan" aria-hidden="true">
        {fan.slice(0, 3).map((ic, i) => <span key={i} className={`t t${i}`}>{GLYPHS.includes(ic) ? <Glyph name={ic} size={20} /> : <span className="icon">{ic}</span>}</span>)}
      </div>
      <b>{title}</b>
      {children && <p>{children}</p>}
      {action && <div className="nv-empty-act">{action}</div>}
    </div>
  );
}

export function ErrorAlert({ error, onRetry }) {
  if (!error) return null;
  return (
    <div className="alert alert-danger d-flex align-items-center justify-content-between gap-3" role="alert">
      <span><span className="icon me-2">error</span>{String(error.message || error)}</span>
      {onRetry && <button type="button" className="btn btn-sm btn-outline-secondary" onClick={onRetry}>Retry</button>}
    </div>
  );
}

/** Loading / error / content in one wrapper. While loading it draws the skeleton of what is coming. */
export function Async({ q, skeleton, children }) {
  if (q.error && !q.data) return <ErrorAlert error={q.error} onRetry={q.reload} />;
  if (!q.data) return skeleton || <BlockSkeleton />;
  return (
    <>
      {q.error && <ErrorAlert error={q.error} onRetry={q.reload} />}
      {children(q.data)}
    </>
  );
}
