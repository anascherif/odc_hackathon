// Loading, empty, error and not-evaluated states (design.md section 6).
import { NOT_EVALUATED } from '../../lib/colours'

export function Loading({ lines = 3, label = 'Loading' }) {
  return (
    <div className="placeholder-glow" aria-busy="true" aria-label={label}>
      {Array.from({ length: lines }).map((_, i) => (
        <span key={i} className="placeholder col-12 mb-2" style={{ width: `${90 - i * 15}%` }} />
      ))}
    </div>
  )
}

export function Empty({ children }) {
  return <p className="nv-empty">{children}</p>
}

export function ErrorAlert({ error, onRetry }) {
  if (!error) return null
  return (
    <div className="alert alert-danger nv-error" role="alert">
      <div>
        <strong>Request failed.</strong> {error.message}
        {error.path ? <div className="nv-caption">{error.path}</div> : null}
      </div>
      {onRetry ? <button type="button" className="btn btn-sm btn-outline-secondary" onClick={onRetry}>Retry</button> : null}
    </div>
  )
}

export function NotEvaluated({ missing }) {
  return (
    <span className="nv-chip" style={{ background: NOT_EVALUATED.bg, color: NOT_EVALUATED.fg }} title={missing ? `Not evaluated: ${missing}` : 'Not evaluated'}>
      n.e.
    </span>
  )
}

export function Badge({ children, title }) {
  return <span className="nv-badge" title={title}>{children}</span>
}
