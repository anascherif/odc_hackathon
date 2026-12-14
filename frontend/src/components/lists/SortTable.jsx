import { useEffect, useMemo, useRef, useState } from 'react';

/** Keep a row visible inside its own scroll box without scrolling the page. */
export function revealRow(tr) {
  const box = tr?.closest('.nv-scroll');
  if (!box || box.scrollHeight <= box.clientHeight) return;
  const head = box.querySelector('thead')?.offsetHeight || 0;
  const top = tr.offsetTop - head; const bottom = tr.offsetTop + tr.offsetHeight;
  if (top < box.scrollTop) box.scrollTop = top;
  else if (bottom > box.scrollTop + box.clientHeight) box.scrollTop = bottom - box.clientHeight;
}

/**
 * Sortable table. columns: [{ key, label, num, render(row), sort(row), nosort }].
 * Sorting is client-side over the rows given. Rows take focus: ↑ ↓ move, Enter opens.
 * hot / onHover link the table to another view (a chart point lights its row and back).
 */
export default function SortTable({ columns, rows, rowKey, onRow, selected, initial, scroll = true, hot, onHover, className = '' }) {
  const [sort, setSort] = useState(initial || null);
  const body = useRef(null);
  const sorted = useMemo(() => {
    if (!sort) return rows;
    const col = columns.find((c) => c.key === sort.key);
    const get = col?.sort || ((r) => r[sort.key]);
    return [...rows].sort((a, b) => {
      const x = get(a); const y = get(b);
      if (x == null) return 1; if (y == null) return -1;
      return (x > y ? 1 : x < y ? -1 : 0) * (sort.dir === 'asc' ? 1 : -1);
    });
  }, [rows, sort, columns]);
  // numbers sort high first, text A→Z first; a second click flips
  const click = (c) => setSort((s) => {
    const first = c.num ? 'desc' : 'asc';
    return { key: c.key, dir: s?.key === c.key ? (s.dir === 'asc' ? 'desc' : 'asc') : first };
  });

  // a point hovered elsewhere brings its row into view
  useEffect(() => {
    if (hot == null || !body.current) return;
    revealRow(body.current.querySelector(`tr[data-key="${CSS.escape(String(hot))}"]`));
  }, [hot]);

  const onKey = (e, r, i) => {
    const step = { ArrowDown: 1, ArrowUp: -1, j: 1, k: -1 }[e.key];
    if (step) {
      e.preventDefault();
      const next = body.current?.children[i + step];
      if (next) { next.focus(); revealRow(next); }
    } else if ((e.key === 'Enter' || e.key === ' ') && onRow) { e.preventDefault(); onRow(r); }
  };

  const table = (
    <div className="nv-tablewrap">
    <table className={`nv-table ${className}`} onMouseLeave={onHover ? () => onHover(null) : undefined}>
      <thead>
        <tr>
          {columns.map((c) => {
            const on = sort?.key === c.key;
            return (
              <th key={c.key} className={c.num ? 'num' : ''} aria-sort={on ? (sort.dir === 'asc' ? 'ascending' : 'descending') : undefined}>
                {c.nosort ? c.label : (
                  <button type="button" className={`nv-sort${on ? ' on' : ''}`} onClick={() => click(c)} title={`Sort by ${c.label}`}>
                    {c.label}
                    <span className="icon" aria-hidden="true">{on && sort.dir === 'asc' ? 'arrow_upward' : 'arrow_downward'}</span>
                  </button>
                )}
              </th>
            );
          })}
        </tr>
      </thead>
      <tbody ref={body}>
        {sorted.map((r, i) => {
          const k = rowKey(r);
          return (
            <tr key={k} data-key={k} tabIndex={onRow ? 0 : undefined} aria-selected={onRow ? selected === k : undefined}
              className={`${onRow ? 'click' : ''}${selected === k ? ' selected' : ''}${hot === k ? ' hot' : ''}`}
              onClick={onRow ? () => onRow(r) : undefined} onKeyDown={onRow ? (e) => onKey(e, r, i) : undefined}
              onMouseEnter={onHover ? () => onHover(k) : undefined} onFocus={onHover ? () => onHover(k) : undefined}>
              {columns.map((c) => <td key={c.key} className={c.num ? 'num' : ''}>{c.render ? c.render(r) : r[c.key]}</td>)}
            </tr>
          );
        })}
      </tbody>
    </table>
    </div>
  );
  return scroll ? <div className="nv-scroll">{table}</div> : table;
}
