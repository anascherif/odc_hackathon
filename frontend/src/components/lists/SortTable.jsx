import { useMemo, useState } from 'react';

/**
 * Sortable table. columns: [{ key, label, num, render(row), sort(row) }].
 * Sorting is client-side over the rows given.
 */
export default function SortTable({ columns, rows, rowKey, onRow, selected, initial, scroll = true }) {
  const [sort, setSort] = useState(initial || null);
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
  const click = (c) => setSort((s) => ({ key: c.key, dir: s?.key === c.key && s.dir === 'desc' ? 'asc' : 'desc' }));
  const table = (
    <div className="nv-tablewrap">
    <table className="nv-table">
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.key} className={`${c.num ? 'num ' : ''}${c.nosort ? '' : 'sortable'}`} onClick={c.nosort ? undefined : () => click(c)}
                aria-sort={sort?.key === c.key ? (sort.dir === 'asc' ? 'ascending' : 'descending') : undefined}>
                {c.label}{sort?.key === c.key ? (sort.dir === 'asc' ? ' ▲' : ' ▼') : ''}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sorted.map((r) => (
            <tr key={rowKey(r)} className={`${onRow ? 'click' : ''}${selected === rowKey(r) ? ' selected' : ''}`} onClick={onRow ? () => onRow(r) : undefined}>
              {columns.map((c) => <td key={c.key} className={c.num ? 'num' : ''}>{c.render ? c.render(r) : r[c.key]}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
  return scroll ? <div className="nv-scroll">{table}</div> : table;
}
