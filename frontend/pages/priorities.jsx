import { useMemo, useState } from 'react';
import { useRouter } from 'next/router';
import TwinPanel from '@/components/twin/TwinPanel';
import Layout from '@/components/layout/Layout';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { num, prob, tnd } from '@/lib/format';
import ActionPlan from '@/components/lists/ActionPlan';
import { Async, Empty } from '@/components/ui/States';
import { ScoreChip, VerdictChip } from '@/components/ui/Chips';
import SortTable from '@/components/lists/SortTable';
import Quadrant, { QUADRANTS } from '@/components/charts/Quadrant';
import ZonePanel from '@/components/panels/ZonePanel';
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
    { key: 'site_code', label: 'Site', render: (r) => <strong>{r.site_code}</strong> },
    { key: 'ville', label: 'Zone', render: (r) => <>{r.ville}<div className="caption">{r.gouvernorat}</div></> },
    { key: 'n', label: 'N impacted', num: true, render: (r) => num(r.n) },
    { key: 'g', label: 'G gravity', num: true },
    { key: 'qos', label: 'Site QoS', num: true, render: (r) => <ScoreChip value={r.qos} /> },
    { key: 'main_verdict', label: 'Main verdict', render: (r) => <VerdictChip verdict={r.main_verdict} /> },
    { key: 'p', label: 'P', num: true, render: (r) => <strong>{r.p}</strong> },
    { key: 'p_tnd', label: 'Value at risk', num: true, render: (r) => <span style={rank === 'tnd' ? { fontWeight: 600 } : null}>{tnd(r.p_tnd)}</span> },
  ];
  const custCols = [
    { key: 'customer_ref', label: 'Customer', render: (r) => <><strong>{r.customer_ref}</strong><div className="caption">{r.offer_name}</div></> },
    { key: 'ville', label: 'Zone', render: (r) => <>{r.ville}<div className="caption">{r.home_site}</div></> },
    { key: 'global', label: 'Score', num: true, render: (r) => <ScoreChip value={r.global} /> },
    { key: 'verdict', label: 'Verdict', render: (r) => <VerdictChip verdict={r.verdict} /> },
    { key: 'churn_p', label: 'Churn', num: true, render: (r) => prob(r.churn_p) },
    { key: 'priority_tnd', label: 'P', num: true, render: (r) => <strong>{tnd(r.priority_tnd)}</strong> },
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
        <div className={site ? 'col-12' : 'col-7'}>
          <div className="nv-box">
            <h2>
              <span className="icon">build</span>Fix first
              <div className="ms-auto d-flex gap-2">
                <div className="nv-seg" role="group" aria-label="List">
                  <button type="button" className={list === 'sites' ? 'on' : ''} onClick={() => setList('sites')}>Sites</button>
                  <button type="button" className={list === 'customers' ? 'on' : ''} onClick={() => setList('customers')}>Customers</button>
                </div>
                {list === 'sites' && (
                  <div className="nv-seg" role="group" aria-label="Rank by">
                    <button type="button" className={rank === 'p' ? 'on' : ''} onClick={() => setRank('p')}>Rule P</button>
                    <button type="button" className={rank === 'tnd' ? 'on' : ''} onClick={() => setRank('tnd')}>Dinars</button>
                  </div>
                )}
              </div>
            </h2>
            {list === 'sites' ? (
              <Async q={sites} lines={10}>
                {(d) => (
                  <>
                    <div className="nv-rule"><span className="icon">info</span><span>{rank === 'p'
                      ? <>Ranked by <code>{d.rule}</code> · N customers below 65, G mean gravity, Rec recurrence. {d.rec_note}</>
                      : <>Ranked by <code>Σ value over 12 months × churn probability × (1 + gravity)</code> of the site&apos;s customers: the dinars at stake.</>}</span></div>
                    {region && (
                      <div className="nv-active-filters">
                        <span className="nv-fchip"><span className="icon">scatter_plot</span>{QUADRANTS[region]}<button type="button" aria-label="Show every quadrant" onClick={() => setRegion(null)}><span className="icon">close</span></button></span>
                        <span className="caption">Sites with at least 3 measured customers</span>
                      </div>
                    )}
                    {d.rows.length === 0 ? <Empty>No site has customers below 65 with these filters.</Empty> : (() => {
                      const rows = region ? d.rows.filter((r) => quadOf.get(r.site_code) === region) : d.rows;
                      return rows.length ? <SortTable columns={columns} rows={rows} rowKey={(r) => r.site_code} selected={site} onRow={(r) => setSite(r.site_code)} hot={hot} onHover={setHot} />
                        : <Empty>No ranked site sits in “{QUADRANTS[region]}”.</Empty>;
                    })()}
                    <div className="caption mt-2">Click a site to simulate its fixes in the digital twin. <kbd className="nv-kbd">↑</kbd> <kbd className="nv-kbd">↓</kbd> move through the list, <kbd className="nv-kbd">↵</kbd> opens.</div>
                  </>
                )}
              </Async>
            ) : (
              <Async q={custs} lines={10}>
                {(d) => (
                  <>
                    <div className="nv-rule"><span className="icon">info</span><span>Ranked by <code>P = value over 12 months × churn probability × (1 + gravity)</code> · measured customers below 65.</span></div>
                    <SortTable columns={custCols} rows={d.rows} rowKey={(r) => r.customer_ref} onRow={(r) => router.push(`/customers?ref=${r.customer_ref}`)} />
                    <div className="caption mt-2"><a href="/customers" onClick={(e) => { e.preventDefault(); router.push('/customers'); }}>Full target list and export</a></div>
                  </>
                )}
              </Async>
            )}
          </div>
        </div>
        <div className={site ? 'col-12' : 'col-5'}>
          <div className="nv-box">
            <h2><span className="icon">scatter_plot</span>Network or experience?</h2>
            <Async q={quad} lines={10}>
              {(d) => <Quadrant data={d} onPoint={(p) => setSite(p.site_code)} hot={hot || site} onHover={setHot} region={region} onRegion={(r) => { setRegion(r); setList('sites'); }} />}
            </Async>
            <div className="caption mt-2"><span className="nv-dot" style={{ background: '#ff7900', borderRadius: '50%' }} />Network fine, customers suffer: look at devices and offers, not the radio. <span className="nv-dot" style={{ background: '#cd3c14', borderRadius: '50%', marginLeft: 4 }} />Weak network and unhappy customers. Sites with at least 3 measured customers. Click a point to open its site, or an empty part of a quadrant to keep only its sites in the list.</div>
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
