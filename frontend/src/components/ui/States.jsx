export function Loading({ lines = 6 }) {
  return <div aria-busy="true">{Array.from({ length: lines }).map((_, i) => <div key={i} className="nv-placeholder" style={{ width: `${60 + ((i * 37) % 40)}%` }} />)}</div>;
}

export function Empty({ children }) {
  return <p className="text-muted py-3 mb-0">{children}</p>;
}

export function ErrorAlert({ error, onRetry }) {
  if (!error) return null;
  return (
    <div className="alert alert-danger d-flex align-items-center justify-content-between" role="alert">
      <span>{String(error.message || error)}</span>
      {onRetry && <button type="button" className="btn btn-sm btn-outline-secondary" onClick={onRetry}>Retry</button>}
    </div>
  );
}

/** Loading / error / content in one wrapper. */
export function Async({ q, lines, children }) {
  if (q.error && !q.data) return <ErrorAlert error={q.error} onRetry={q.reload} />;
  if (!q.data) return <Loading lines={lines} />;
  return (
    <>
      {q.error && <ErrorAlert error={q.error} onRetry={q.reload} />}
      {children(q.data)}
    </>
  );
}
