import { useState } from 'react';
import Link from 'next/link';
import { api } from '@/lib/api';
import { useApi } from '@/lib/useApi';
import { date } from '@/lib/format';
import { Async, Empty, ErrorAlert } from '@/components/ui/States';
import { ActionPlanSkeleton } from '@/components/ui/Skeleton';
import { Tag } from '@/components/ui/Chips';

export const STATUS = { to_validate: 'To validate', in_progress: 'In progress', done: 'Done', rejected: 'Rejected' };
const NEXT = { to_validate: [['in_progress', 'Validate'], ['rejected', 'Reject']], in_progress: [['done', 'Mark done']] };
const ORDER = ['to_validate', 'in_progress', 'done', 'rejected'];

/** The action plan. A person moves each action: to validate → in progress → done. The app never does. */
export default function ActionPlan({ refreshKey, compact = false }) {
  const q = useApi('/actions', { k: refreshKey });
  const [error, setError] = useState(null);
  const move = async (id, status) => {
    setError(null);
    try { await api.patch(`/actions/${id}`, { status }); q.reload(); } catch (e) { setError(e); }
  };
  return (
    <Async q={q} skeleton={<ActionPlanSkeleton />}>
      {(rows) => {
        if (rows.length === 0) {
          return (
            <Empty title="No action yet" icons={['cell_tower', 'add_task', 'person']}
              action={<Link href="/priorities" className="nv-act primary"><span className="icon">bolt</span>Open the sites to fix first</Link>}>
              Create one from a site in the digital twin, a zone or a customer. A person then moves it: to validate, in progress, done.
            </Empty>
          );
        }
        const counts = ORDER.map((s) => [s, rows.filter((r) => r.status === s).length]);
        const shown = compact ? rows.slice(0, 5) : rows;
        return (
          <>
            <ErrorAlert error={error} />
            <div className="nv-flow">
              {counts.map(([s, n], i) => (
                <div key={s} className={`step s-${s}${n ? '' : ' empty'}`}>
                  <b>{n}</b><span>{STATUS[s]}</span>
                  {i < 2 && <span className="icon arrow">arrow_forward</span>}
                </div>
              ))}
            </div>
            <table className="nv-table">
              <thead><tr>{!compact && <th>#</th>}<th>{compact ? 'Target' : 'Created'}</th>{!compact && <th>Target</th>}<th>Action</th>{!compact && <th>Owner</th>}<th>Status</th>{!compact && <th />}</tr></thead>
              <tbody>{shown.map((a) => (
                <tr key={a.id}>
                  {!compact && <td>{a.id}</td>}
                  {compact ? <td><strong>{a.target}</strong><div className="caption">{a.owner}</div></td> : <td>{date(a.created_at)}</td>}
                  {!compact && <td>{a.kind} · <strong>{a.target}</strong></td>}
                  <td>{a.title}</td>
                  {!compact && <td>{a.owner}</td>}
                  <td><Tag ok={a.status === 'done'} warn={a.status === 'to_validate'}>{STATUS[a.status] || a.status}</Tag></td>
                  {!compact && (
                    <td className="text-end text-nowrap">{(NEXT[a.status] || []).map(([s, l]) => (
                      <button key={s} type="button" className={`btn btn-sm ms-1 ${s === 'rejected' ? 'btn-outline-secondary' : 'btn-outline-dark'}`} onClick={() => move(a.id, s)}>{l}</button>
                    ))}</td>
                  )}
                </tr>
              ))}</tbody>
            </table>
            {compact && rows.length > shown.length && <div className="caption mt-2"><Link href="/priorities">{rows.length - shown.length} more in Priorities</Link></div>}
          </>
        );
      }}
    </Async>
  );
}
