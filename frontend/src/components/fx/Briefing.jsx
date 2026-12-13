/**
 * The morning briefing: a few facts computed from the data, all on screen at once (21st "Insight Cards"
 * pattern: figure, one sentence, where to act). A carousel showed one fact in five; a grid shows them all.
 * items: [{ figure, unit, text, cta, onOpen }]
 */
export default function Briefing({ items }) {
  if (!items.length) return null;
  return (
    <section className="nv-insights" aria-label="What to know today">
      <div className="nv-insights-head">
        <h2>Briefing</h2>
        <span className="caption">{items.length} facts read from today’s figures, each with where to act</span>
      </div>
      <div className="nv-insights-grid">
        {items.map((it, k) => (
          <article key={k} className="nv-insight" style={{ '--k': k }}>
            <div className="fig">{it.figure}{it.unit && <small>{it.unit}</small>}</div>
            <p>{it.text}</p>
            {it.onOpen && (
              <button type="button" className="go" onClick={it.onOpen}>
                <span>{it.cta}</span>
                <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8h10M9 4l4 4-4 4" /></svg>
              </button>
            )}
          </article>
        ))}
      </div>
    </section>
  );
}
