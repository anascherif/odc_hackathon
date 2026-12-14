import { useMemo, useState } from 'react';
import { useRouter } from 'next/router';
import TwinPanel from '@/components/twin/TwinPanel';
import Layout from '@/components/layout/Layout';
import Segmented from '@/components/fx/Segmented';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { num, prob, tnd } from '@/lib/format';
import ActionPlan from '@/components/lists/ActionPlan';
import { Async, Empty } from '@/components/ui/States';
import { ScoreChip, VerdictChip } from '@/components/ui/Chips';
import SortTable from '@/components/lists/SortTable';
import Quadrant, { QUADRANTS } from '@/components/charts/Quadrant';
import ZonePanel from '@/components/panels/ZonePanel';
import How from '@/components/ui/How';
import { useToast } from '@/components/ui/Toast';

export default function Priorities() {
  const { filters } = useFilters();
  const [rank, setRank] = useState('p');
  const [list, setList] = useState('sites');
  const sites = useApi('/priorities/sites', { ...filters, limit: 30, by: rank });
  const custs = useApi(list === 'customers' ? '/customers' : null, { ...filters, sort: 'priority', score_max: 65, limit: 15 });
  const quad = useApi('/quadrant', filters);
  const router = useRouter();
  const { site = null, tab = 'twin' } = router.query;
  const nav = (patch) => router.replace({ pathname: '/priorities', query: Object.fromEntries(Object.entries({ ...router.query, ...patch }).filter(([, v]) => v)) }, undefined, { shallow: true });
  const setSite = (s) => nav({ site: s || '' });
  const [toast, setToast] = useToast();
  const [actionsKey, setActionsKey] = useState(0);
  // linked views: a row lights its point, a point lights its row; a quadrant narrows the list
  const [hot, setHot] = useState(null);
  const [region, setRegion] = useState(null);
  const quadOf = useMemo(() => new Map((quad.data?.points || []).map((p) => [p.site_code, p.quadrant])), [quad.data]);
  const notify = (m) => { setToast(m); setActionsKey((k) => k + 1); };

  const columns = [
    { key: 'rank', label: '#', num: true, sort: (r) => -r.rank, render: (r) => <span className="nv-rank" title={`Impact score P = ${r.p}`}>{r.rank}</span> },
    { key: 'site_code', label: 'Site', render: (r) => <><strong>{r.site_code}</strong><div className="caption">{r.ville}{r.gouvernorat ? `, ${r.gouvernorat}` : ''}</div></> },
    { key: 'n', label: 'Unhappy customers', num: true, render: (r) => <>{num(r.n)}<div className="caption">{r.g >= 1.5 ? 'most below 50' : 'mostly 50 to 65'}</div></> },
    { key: 'main_verdict', label: 'Probable cause', render: (r) => <><VerdictChip verdict={r.main_verdict} />{r.qos != null && <div className="caption">Network score {Math.round(r.qos)}</div>}</> },
    { key: 'action', label: 'Suggested fix', sort: (r) => r.action?.name, render: (r) => (r.action?.name
      ? <span className="nv-fixname" title={r.action.reason || ''}>{r.action.name}<small>simulated in the twin</small></span>
      : <span className="caption" title={r.action?.reason || ''}>{r.main_verdict === 'network' ? 'Open to simulate' : 'Not a network fix'}</span>) },
    { key: 'p_tnd', label: 'Money at risk', num: true, render: (r) => <strong>{tnd(r.p_tnd)}</strong> },
  ];
  const custCols = [
    { key: 'customer_ref', label: 'Customer', render: (r) => <><strong>{r.customer_ref}</strong><div className="caption">{r.ville}, {r.gouvernorat}</div></> },
    { key: 'global', label: 'Score', num: true, render: (r) => <><ScoreChip value={r.global} /><div className="caption">experience {r.qoe != null ? Math.round(r.qoe) : 'n.e.'}</div></> },
    { key: 'verdict', label: 'Problem and next step', render: (r) => <><VerdictChip verdict={r.verdict} /><div className="caption">{r.action}</div></> },
    { key: 'priority_tnd', label: 'Money at risk', num: true, render: (r) => <><strong>{tnd(r.priority_tnd)}</strong><div className="caption">{prob(r.churn_p)} may leave</div></> },
  ];

  return (
    <Layout title="Priorities" side={site && (
      <>
        <div className="d-flex align-items-center justify-content-between mb-2">
          <div><div className="caption">Site</div><h2 style={{ fontSize: 20, letterSpacing: '-.02em' }}>{site}</h2></div>
          <button type="button" className="btn-close" aria-label="Close panel" onClick={() => setSite(null)} />
        </div>
        <div className="nv-tabs2" role="tablist">
          <button type="button" role="tab" aria-selected={tab === 'twin'} className={tab === 'twin' ? 'on' : ''} onClick={() => nav({ tab: 'twin' })}><span className="icon">science</span>Digital twin</button>
          <button type="button" role="tab" aria-selected={tab === 'site'} className={tab === 'site' ? 'on' : ''} onClick={() => nav({ tab: 'site' })}><span className="icon">cell_tower</span>Site</button>
        </div>
        {tab === 'twin' ? <TwinPanel key={site} site={site} onToast={notify} /> : <ZonePanel key={site} level="site" id={site} onClose={() => setSite(null)} onToast={notify} />}
      </>
    )}>

      <div className="row g-3">
        <div className={site ? 'col-12' : 'col-7 nv-prio-main'}>
          <div className="nv-box">
            <h2>
              <span className="icon">build</span>Fix first
              <div className="ms-auto d-flex gap-2">
                <Segmented label="List" value={list} onChange={setList} options={[['sites', 'Sites'], ['customers', 'Customers']]} />
                {list === 'sites' && <Segmented label="Rank by" value={rank} onChange={setRank} options={[['p', 'Most impact'], ['tnd', 'Most money at risk']]} />}
              </div>
            </h2>
            {list === 'sites' ? (
              <Async q={sites} lines={10}>
                {(d) => (
                  <>
                    <div className="nv-sum">
                      <span><b>{num(d.rows.length)}</b> sites</span>
                      <span><b>{num(d.rows.reduce((t, r) => t + (r.n || 0), 0))}</b> unhappy customers</span>
                      <span><b>{tnd(d.rows.reduce((t, r) => t + (r.p_tnd || 0), 0))}</b> at risk over 12 months</span>
                      <How label="How is this ranked?" className="ms-auto">
                        {rank === 'p'
                          ? <p>By <b>impact</b>: the number of unhappy customers on the site (score below 65), counted twice when they are below 50, and raised when the site was degraded several of the last four weeks{d.rows.every((r) => r.rec == null) ? ' (not available yet: counted as nothing for now)' : ''}. Rule: <code>{d.rule}</code>.</p>
                          : <p>By <b>money at risk</b>: for each unhappy customer, a year of what they pay × their chance to leave × (1 + how bad their experience is), added up per site.</p>}
                        {d.action_note && <p>{d.action_note}</p>}
                      </How>
                    </div>
                    {region && (
                      <div className="nv-active-filters">
                        <span className="nv-fchip"><span className="icon">scatter_plot</span>{QUADRANTS[region]}<button type="button" aria-label="Show every quadrant" onClick={() => setRegion(null)}><span className="icon">close</span></button></span>
                        <span className="caption">Sites with at least 3 measured customers</span>
                      </div>
                    )}
                    {d.rows.length === 0 ? <Empty>No site has customers below 65 with these filters.</Empty> : (() => {
                      const ranked = d.rows.map((r, i) => ({ ...r, rank: i + 1 }));
                      const rows = region ? ranked.filter((r) => quadOf.get(r.site_code) === region) : ranked;
                      return rows.length ? <SortTable columns={site ? columns.filter((c) => c.key !== 'main_verdict') : columns} rows={rows} rowKey={(r) => r.site_code} selected={site} onRow={(r) => setSite(r.site_code)} hot={hot} onHover={setHot} />
                        : <Empty>No ranked site sits in “{QUADRANTS[region]}”.</Empty>;
                    })()}
                    <div className="caption mt-2">Open a site to compare its fixes in the digital twin <span className="nv-keys-inline"><kbd className="nv-kbd">↑</kbd><kbd className="nv-kbd">↓</kbd> move <kbd className="nv-kbd">↵</kbd> open</span></div>
                  </>
                )}
              </Async>
            ) : (
              <Async q={custs} lines={10}>
                {(d) => (
                  <>
                    <div className="nv-sum">
                      <span>Unhappy customers, the most money at risk first</span>
                      <How label="How is this ranked?" className="ms-auto"><p>A year of what the customer pays × their chance to leave × (1 + how bad their experience is). Rule: <code>P = value over 12 months × churn probability × (1 + gravity)</code>.</p></How>
                    </div>
                    <SortTable columns={custCols} rows={d.rows} rowKey={(r) => r.customer_ref} onRow={(r) => router.push(`/customers?ref=${r.customer_ref}`)} />
                    <div className="caption mt-2"><a href="/customers" onClick={(e) => { e.preventDefault(); router.push('/customers'); }}>Full target list and export</a></div>
                  </>
                )}
              </Async>
            )}
          </div>
        </div>
        <div className={site ? 'col-12' : 'col-5 nv-prio-side'}>
          <div className="nv-box">
            <h2><span className="icon">scatter_plot</span>Is it the network?</h2>
            <Async q={quad} lines={10}>
              {(d) => <Quadrant data={d} onPoint={(p) => setSite(p.site_code)} hot={hot || site} onHover={setHot} region={region} onRegion={(r) => { setRegion(r); setList('sites'); }} />}
            </Async>
            <ul className="nv-qread">
              <li><span className="nv-dot" style={{ background: '#cd3c14', borderRadius: '50%' }} /><span><b>Top left: weak network, unhappy customers.</b> A network fix should help.</span></li>
              <li><span className="nv-dot" style={{ background: '#ff7900', borderRadius: '50%' }} /><span><b>Top right: network fine, customers still unhappy.</b> Look at devices and offers, not the radio.</span></li>
            </ul>
            <div className="caption mt-1">Each dot is a site with at least 3 measured customers. Click a dot to open it, or an empty corner to keep only its sites in the list.</div>
          </div>
        </div>
      </div>

      <div className="nv-box">
        <h2><span className="icon">task_alt</span>Action plan</h2>
        <ActionPlan refreshKey={actionsKey} />
        <div className="caption mt-2">A person moves each action: to validate → in progress → done. Every change is written to the audit log (Trust view).</div>
      </div>
      {toast}
    </Layout>
  );
}
