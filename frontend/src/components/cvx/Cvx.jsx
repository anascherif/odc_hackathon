import { useState } from 'react';
import { api } from '@/lib/api';
import { useApi } from '@/lib/useApi';
import { isNum } from '@/lib/format';
import { Async, Empty, ErrorAlert } from '@/components/ui/States';
import { SkChart } from '@/components/ui/Skeleton';
import Ticker from '@/components/fx/Ticker';
import { STATUS } from '@/components/lists/ActionPlan';

/** Shared pieces of the castvalue-style pages (overview, priorities): orbs, headline cards, the action plan. */

// gradient orbs (DiceBear Glass, CC0) and each one's own hue
export const ORB_HEX = { mint: '#47ebb4', red: '#eb4762', amber: '#ebb447', violet: '#6247eb', pink: '#eb4799', lime: '#b4eb47', sky: '#5ec8f2' };

export function Orb({ name, size = 30, grey = false }) {
  return <img className={`cvx-orb${grey ? ' grey' : ''}`} src={`/img/orbs/${name}.svg`} alt="" width={size} height={size} style={{ width: size, height: size }} />;
}

/** One headline card: orb and label, the figure, a pill, one line. Clickable when onPick is given. */
export function Kpi({ x, k, on = false, onPick }) {
  const pick = onPick ? () => onPick(x.key) : undefined;
  return (
    <div role={pick ? 'button' : undefined} tabIndex={pick ? 0 : undefined} aria-pressed={pick ? on : undefined}
      className={`cvx-kpi${on ? ' on' : ''}${pick ? '' : ' still'}`} style={{ '--k': k, '--kc': x.c, '--tc': x.tc || x.c }}
      onClick={pick} onKeyDown={pick ? (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); } } : undefined}>
      <span className="cvx-who"><Orb name={x.orb} size={30} />{x.label}</span>
      <div className="val"><strong>{isNum(x.value) ? <Ticker value={Math.round(x.value)} /> : 'n.e.'}</strong>{x.unit && <small>{x.unit}</small>}{x.tag && <span className="tag">{x.tag}</span>}</div>
      <p>{x.sub}</p>
    </div>
  );
}

const PLAN_TONE = { to_validate: '#ebb447', in_progress: '#5ec8f2', done: '#4caf50', rejected: '#8a8a8a' };
const NEXT = { to_validate: [['in_progress', 'Validate'], ['rejected', 'Reject']], in_progress: [['done', 'Mark done']] };

/**
 * The action plan: how many at each step, then one line per action. A person moves each action
 * (to validate → in progress → done); with `full`, every action is listed with its buttons.
 */
export function PlanList({ full = false, refreshKey }) {
  const q = useApi('/actions', { k: refreshKey });
  const [error, setError] = useState(null);
  const move = async (id, status) => {
    setError(null);
    try { await api.patch(`/actions/${id}`, { status }); q.reload(); } catch (e) { setError(e); }
  };
  return (
    <Async q={q} skeleton={<SkChart height={180} />}>
      {(rows) => {
        if (!rows.length) return <Empty icon="add_task">No action yet. Create one from a site, a zone or a customer.</Empty>;
        const shown = full ? rows : rows.slice(0, 5);
        return (
          <>
            <ErrorAlert error={error} />
            <div className="cvx-cells mini">
              {['to_validate', 'in_progress', 'done'].map((st, i) => (
                <div key={st} className="cvx-cell" style={{ '--k': i }}>
                  <span className="lbl"><i style={{ background: PLAN_TONE[st] }} />{STATUS[st]}</span>
                  <div className="val"><strong>{rows.filter((r) => r.status === st).length}</strong></div>
                </div>
              ))}
            </div>
            <div className={`cvx-plan${full ? ' full' : ''}`}>
              {shown.map((a) => (
                <div key={a.id} className="it">
                  <span className="who"><b>{a.target}</b><small>{a.owner}</small></span>
                  <span className="what">{a.title}</span>
                  <span className="end">
                    {full && (NEXT[a.status] || []).map(([s, l]) => (
                      <button key={s} type="button" className={`cvx-btn${s === 'rejected' ? ' ghost' : ''}`} onClick={() => move(a.id, s)}>{l}</button>
                    ))}
                    <span className="tag" style={{ '--tc': PLAN_TONE[a.status] }}>{STATUS[a.status] || a.status}</span>
                  </span>
                </div>
              ))}
            </div>
          </>
        );
      }}
    </Async>
  );
}
