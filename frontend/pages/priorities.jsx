import { useState } from 'react';
import Layout from '@/components/layout/Layout';
import { api } from '@/lib/api';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { date, num, tnd } from '@/lib/format';
import { Async, Empty, ErrorAlert } from '@/components/ui/States';
import { ScoreChip, Tag, VerdictChip } from '@/components/ui/Chips';
import SortTable from '@/components/lists/SortTable';
import Quadrant from '@/components/charts/Quadrant';
import ZonePanel from '@/components/panels/ZonePanel';
import { useToast } from '@/components/ui/Toast';

const STATUS = { to_validate: 'To validate', in_progress: 'In progress', done: 'Done', rejected: 'Rejected' };
const NEXT = { to_validate: [['in_progress', 'Validate'], ['rejected', 'Reject']], in_progress: [['done', 'Mark done']] };

function ActionPlan({ refreshKey }) {
  const q = useApi('/actions', { k: refreshKey });
  const [error, setError] = useState(null);
  const move = async (id, status) => {
    setError(null);
    try { await api.patch(`/actions/${id}`, { status }); q.reload(); } catch (e) { setError(e); }
  };
  return (
    <Async q={q} lines={4}>
      {(rows) => (
        <>
          <ErrorAlert error={error} />
          {rows.length === 0 ? <Empty>No action yet. Create one from a zone, a site or a customer.</Empty> : (
            <table className="nv-table">
              <thead><tr><th>#</th><th>Created</th><th>Target</th><th>Action</th><th>Owner</th><th>Status</th><th /></tr></thead>
              <tbody>{rows.map((a) => (
                <tr key={a.id}>
                  <td>{a.id}</td><td>{date(a.created_at)}</td><td>{a.kind} · <strong>{a.target}</strong></td><td>{a.title}</td><td>{a.owner}</td>
                  <td><Tag ok={a.status === 'done'}>{STATUS[a.status] || a.status}</Tag></td>
                  <td className="text-end text-nowrap">{(NEXT[a.status] || []).map(([s, l]) => (
                    <button key={s} type="button" className={`btn btn-sm ms-1 ${s === 'rejected' ? 'btn-outline-secondary' : 'btn-outline-dark'}`} onClick={() => move(a.id, s)}>{l}</button>
                  ))}</td>
                </tr>
              ))}</tbody>
            </table>
          )}
        </>
      )}
    </Async>
  );
}

export default function Priorities() {
  const { filters } = useFilters();
  const sites = useApi('/priorities/sites', { ...filters, limit: 30 });
  const quad = useApi('/quadrant', filters);
  const [site, setSite] = useState(null);
  const [toast, setToast] = useToast();
  const [actionsKey, setActionsKey] = useState(0);
  const notify = (m) => { setToast(m); setActionsKey((k) => k + 1); };

  const columns = [
    { key: 'site_code', label: 'Site', render: (r) => <strong>{r.site_code}</strong> },
    { key: 'ville', label: 'Zone', render: (r) => <>{r.ville}<div className="caption">{r.gouvernorat}</div></> },
    { key: 'n', label: 'N impacted', num: true, render: (r) => num(r.n) },
    { key: 'g', label: 'G gravity', num: true },
    { key: 'qos', label: 'Site QoS', num: true, render: (r) => <ScoreChip value={r.qos} /> },
    { key: 'main_verdict', label: 'Main verdict', render: (r) => <VerdictChip verdict={r.main_verdict} /> },
    { key: 'p', label: 'P', num: true, render: (r) => <strong>{r.p}</strong> },
    { key: 'p_tnd', label: 'Value at risk', num: true, render: (r) => tnd(r.p_tnd) },
  ];

  return (
    <Layout title="Priorities" side={site && <ZonePanel key={site} level="site" id={site} onClose={() => setSite(null)} onToast={notify} />}>
      <div className="nv-head">
        <div>
          <h1>Which sites do we fix first?</h1>
          <div className="caption">Sites ranked by customers impacted and how badly. Click a site for its panel and to create an action.</div>
        </div>
      </div>

      <div className="row g-3">
        <div className="col-7">
          <div className="nv-box">
            <h2>Fix-first list</h2>
            <Async q={sites} lines={10}>
              {(d) => (
                <>
                  <div className="nv-rule">Ranking: <strong>{d.rule}</strong> · N customers below 65, G mean gravity, Rec recurrence. {d.rec_note}</div>
                  {d.rows.length === 0 ? <Empty>No site has customers below 65 with these filters.</Empty>
                    : <SortTable columns={columns} rows={d.rows} rowKey={(r) => r.site_code} selected={site} onRow={(r) => setSite(r.site_code)} />}
                </>
              )}
            </Async>
          </div>
        </div>
        <div className="col-5">
          <div className="nv-box">
            <h2>Network or customer experience?</h2>
            <Async q={quad} lines={10}>
              {(d) => <Quadrant data={d} onPoint={(p) => setSite(p.site_code)} />}
            </Async>
            <div className="caption mt-2">Orange points: network looks fine but customers suffer. Look at devices and offers there, not the radio. Source: customer_scores by home site, sites with at least 3 measured customers.</div>
          </div>
        </div>
      </div>

      <div className="nv-box">
        <h2>Action plan</h2>
        <ActionPlan refreshKey={actionsKey} />
        <div className="caption mt-2">Every change is written to the audit log (Trust view).</div>
      </div>
      {toast}
    </Layout>
  );
}
