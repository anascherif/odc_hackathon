/**
 * Horizontal bars with direct labels; axis starts at zero.
 * A row can carry a second line (sub) under its label, like a ranked list.
 * With onPick, each bar is a button: active lights one row and quiets the others.
 */
export default function HBars({ rows, max, format = (v) => v, onPick, active = null, labelWidth }) {
  const top = max ?? Math.max(1, ...rows.map((r) => r.value));
  const total = rows.reduce((s, r) => s + (r.value || 0), 0);
  return (
    <div className={onPick ? 'nv-hbars pick' : 'nv-hbars'}>
      {rows.map((r) => {
        const inner = (
          <>
            <span className="lbl" title={r.label}><span className="text-truncate">{r.label}</span>{r.sub && <small className="text-truncate">{r.sub}</small>}</span>
            <div className="track"><div className="fill" style={{ width: `${(100 * r.value) / top}%`, ...(r.colour ? { background: r.colour } : {}) }} /></div>
            <strong className="num">{format(r.value)}</strong>
          </>
        );
        // only a list that can be picked has a selected row (undefined === undefined used to light every row)
        const on = onPick && active != null && active === r.key;
        const cls = `nv-hbar${onPick && active != null && !on ? ' quiet' : ''}${on ? ' on' : ''}`;
        const style = labelWidth ? { gridTemplateColumns: `${labelWidth}px 1fr 54px` } : undefined;
        return onPick ? (
          <button key={r.label} type="button" className={cls} style={style} aria-pressed={on} onClick={() => onPick(on ? null : r.key)}
            title={`${r.label}: ${total ? Math.round((100 * r.value) / total) : 0} % of the total. Click to follow it month by month.`}>{inner}</button>
        ) : <div key={r.label} className={cls} style={style}>{inner}</div>;
      })}
    </div>
  );
}
