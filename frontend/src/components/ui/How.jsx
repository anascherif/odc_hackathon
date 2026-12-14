/**
 * "How is this calculated?": the rule behind a figure, one click away instead of in the way.
 * A native <details>, so it opens with the keyboard and works without script.
 */
export default function How({ label = 'How is this calculated?', children, className = '' }) {
  return (
    <details className={`nv-how ${className}`}>
      <summary>
        <svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.25" /><path d="M6.4 6.3a1.7 1.7 0 0 1 3.2.7c0 1.2-1.6 1.4-1.6 2.4M8 11.4v.1" /></svg>
        <span>{label}</span>
        <svg className="chev" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" /></svg>
      </summary>
      <div className="nv-how-body">{children}</div>
    </details>
  );
}
