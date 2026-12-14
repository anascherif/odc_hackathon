import { useMemo, useState } from 'react';
import { useRouter } from 'next/router';
import TwinPanel from '@/components/twin/TwinPanel';
import Layout from '@/components/layout/Layout';
import Segmented from '@/components/fx/Segmented';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { VERDICTS, VERDICT_WHY, grid, isNum, num, prob, tnd } from '@/lib/format';
import { Async, Empty } from '@/components/ui/States';
import { PriorityCustomersSkeleton, PrioritySitesSkeleton, QuadrantSkeleton } from '@/components/ui/Skeleton';
import SortTable from '@/components/lists/SortTable';
import SiteScatter, { QUAD } from '@/components/charts/SiteScatter';
import ZonePanel from '@/components/panels/ZonePanel';
import How from '@/components/ui/How';
import Glyph from '@/components/ui/Glyph';
import { useToast } from '@/components/ui/Toast';
import { Kpi, ORB_HEX, Orb, PlanList } from '@/components/cvx/Cvx';
import { avatarFor } from '@/components/crm/Crm';
import { segmentName } from '@/components/crm/customer';

// one orb per probable cause, as on the overview's "Who owns the problem?"
const CAUSE_ORB = { network: 'sky', device: 'pink', customer_side: 'amber-2', low_usage: 'lime', undetermined: 'violet' };
const fmtK = (v) => (v >= 1000 ? `${num(Math.round(v / 1000))}k TND` : tnd(v));

/** castvalue's "share of maximum": a short bar and the figure. */
function Bar({ v, max, c, children }) {
  return <span className="cvx-sbar"><i><b style={{ width: `${Math.max(2, Math.min(100, (100 * (v || 0)) / (max || 1)))}%`, background: c }} /></i><strong>{children}</strong></span>;
}
const Pill = ({ c, children }) => <span className="cvx-pill" style={{ '--tc': c }}>{children}</span>;

export default function Priorities() {
  const { filters } = useFilters();
  const [rank, setRank] = useState('p');
  const [list, setList] = useState('sites');
  // the ranked list first (fast), then the same list with the digital twin's fix per site (slow when not cached)
  const sitesFast = useApi('/priorities/sites', { ...filters, limit: 30, by: rank, actions: false });
  const sitesFull = useApi('/priorities/sites', { ...filters, limit: 30, by: rank });
  const simulating = !sitesFull.data && !sitesFull.error;
  const sites = sitesFull.data ? sitesFull
    : { ...sitesFast, data: sitesFast.data && { ...sitesFast.data, rows: sitesFast.data.rows.map((r) => ({ ...r, action: simulating ? 'pending' : null })) } };
  const custs = useApi(list === 'customers' ? '/customers' : null, { ...filters, sort: 'priority', score_max: 65, limit: 15 });
  const segs = useApi(list === 'segments' ? '/priorities/segments' : null, filters);
  const quad = useApi('/quadrant', filters);
  const router = useRouter();
  const { site = null, tab = 'twin' } = router.query;
  const nav = (patch) => router.replace({ pathname: '/priorities', query: Object.fromEntries(Object.entries({ ...router.query, ...patch }).filter(([, v]) => v)) }, undefined, { shallow: true });
  const setSite = (s) => nav({ site: s || '' });
  const [toast, setToast] = useToast();
  const [actionsKey, setActionsKey] = useState(0);
  // linked views: a row lights its point, a point lights its row; a group of the chart or a cause narrows the list
  const [hot, setHot] = useState(null);
  const [region, setRegion] = useState(null);
  const [cause, setCause] = useState(null);
  const quadOf = useMemo(() => new Map((quad.data?.points || []).map((p) => [p.site_code, p.quadrant])), [quad.data]);
  const notify = (m) => { setToast(m); setActionsKey((k) => k + 1); };
  const pickRegion = (q) => { setRegion(region === q ? null : q); setList('sites'); };

  const rows = sites.data?.rows || [];
  const maxTnd = Math.max(0, ...rows.map((r) => r.p_tnd || 0));
  const unhappy = rows.reduce((t, r) => t + (r.n || 0), 0);
  const atRisk = rows.reduce((t, r) => t + (r.p_tnd || 0), 0);
  const netSites = rows.filter((r) => r.main_verdict === 'network');
  const netShare = unhappy ? (100 * netSites.reduce((t, r) => t + (r.n || 0), 0)) / unhappy : null;
  const kpis = [
    { key: 'sites', orb: 'sky', label: 'Sites to fix first', c: ORB_HEX.sky, value: rows.length, unit: '', tag: rank === 'p' ? 'by impact' : 'by money', sub: <>ranked from <b>{num(quad.data?.points?.length)}</b> measured sites</> },
    { key: 'unhappy', orb: 'red', label: 'Unhappy customers', c: ORB_HEX.red, value: unhappy, unit: '', tag: null, sub: <>below 65 on these <b>{rows.length}</b> sites</> },
    { key: 'risk', orb: 'amber', label: 'Money at risk', c: ORB_HEX.amber, value: atRisk, unit: 'TND', tag: null, sub: 'over 12 months, on these sites' },
    { key: 'network', orb: 'lime', label: 'The network is the cause', c: ORB_HEX.lime, value: netSites.length, unit: 'sites', tag: isNum(netShare) ? `${Math.round(netShare)} %` : null, sub: cause === 'network' ? 'Only these sites in the list: click again for all' : <>of the unhappy customers: <b>a radio fix</b> should help</> },
  ];

  const columns = [
    { key: 'rank', label: '#', num: true, sort: (r) => -r.rank, render: (r) => <span className="cvx-rank" title={`Impact score P = ${r.p}`}>{r.rank}</span> },
    { key: 'site_code', label: 'Site', render: (r) => <span className="cvx-whocell"><Orb name={CAUSE_ORB[r.main_verdict] || 'violet'} size={26} /><span><b>{r.site_code}</b><small>{r.ville}{r.gouvernorat ? `, ${r.gouvernorat}` : ''}</small></span></span> },
    { key: 'n', label: 'Unhappy', num: true, render: (r) => <span className="cvx-two"><b>{num(r.n)}</b><small>{r.g >= 1.5 ? 'most below 50' : 'mostly 50 to 65'}</small></span> },
    { key: 'main_verdict', label: 'Probable cause', render: (r) => <span className="cvx-two"><Pill c={VERDICTS[r.main_verdict]?.c}>{VERDICTS[r.main_verdict]?.label || 'Undetermined'}</Pill>{r.qos != null && <small>Network score {Math.round(r.qos)}</small>}</span> },
    { key: 'action', label: 'Next step', sort: (r) => r.action?.cost_tnd ?? Infinity, render: (r) => <NextStep r={r} /> },
    { key: 'p_tnd', label: 'Money at risk', num: true, render: (r) => <Bar v={r.p_tnd} max={maxTnd} c={ORB_HEX.amber}>{tnd(r.p_tnd)}</Bar> },
  ];
  const maxCust = Math.max(0, ...(custs.data?.rows || []).map((r) => r.priority_tnd || 0));
  const custCols = [
    { key: 'customer_ref', label: 'Customer', render: (r) => <span className="cvx-whocell"><img className="cvx-av" src={avatarFor(r.customer_ref)} alt="" width={26} height={26} /><span><b>{r.customer_ref}</b><small>{r.ville}, {r.gouvernorat}</small></span></span> },
    { key: 'global', label: 'Score', num: true, render: (r) => <span className="cvx-two"><Pill c={grid(r.global).c}>{isNum(r.global) ? Math.round(r.global) : 'n.e.'}/100</Pill><small>QoE {isNum(r.qoe) ? Math.round(r.qoe) : 'n.e.'}</small></span> },
    { key: 'verdict', label: 'Problem and next step', render: (r) => <span className="cvx-two"><Pill c={VERDICTS[r.verdict]?.c || VERDICTS.undetermined.c}>{VERDICTS[r.verdict]?.label || 'No problem found'}</Pill><small>{r.action}</small></span> },
    { key: 'churn_p', label: 'May leave', num: true, render: (r) => <b>{prob(r.churn_p)}</b> },
    { key: 'priority_tnd', label: 'Money at risk', num: true, render: (r) => <Bar v={r.priority_tnd} max={maxCust} c={ORB_HEX.amber}>{tnd(r.priority_tnd)}</Bar> },
  ];
  const maxSeg = Math.max(0, ...(segs.data?.rows || []).map((r) => r.priority_tnd || 0));
  const segCols = [
    { key: 'segment', label: 'Segment', render: (r) => <span className="cvx-two seg"><b>{r.segment.slice(0, 2)} · {r.name || segmentName(r.segment)}</b><small className="wrap" title={`${r.who} ${r.action}`}>{r.action}</small></span> },
    { key: 'customers', label: 'Customers', num: true, render: (r) => <span className="cvx-two"><b>{num(r.customers)}</b><small>{num(r.measured)} measured</small></span> },
    { key: 'share_below_65', label: 'Below 65', num: true, render: (r) => <b>{r.share_below_65 == null ? 'n.e.' : `${r.share_below_65.toFixed(1)} %`}</b> },
    { key: 'technical_risk', label: 'Technical next month', num: true, render: (r) => (r.technical_risk == null ? '—' : <Bar v={r.technical_risk} max={1} c={ORB_HEX.sky}>{prob(r.technical_risk)}</Bar>) },
    { key: 'churn_expected', label: 'Churners', num: true, render: (r) => <b>{num(r.churn_expected)}</b> },
    { key: 'priority_tnd', label: 'Money at risk', num: true, render: (r) => <Bar v={r.priority_tnd} max={maxSeg} c={ORB_HEX.amber}>{tnd(r.priority_tnd)}</Bar> },
  ];

  const LISTS = {
    sites: ['Sites to fix first', rank === 'p' ? 'the most impact first' : 'the most money at risk first'],
    customers: ['Customers to call first', 'unhappy, the most money at risk first'],
    segments: ['Segments to target', 'the most money at risk first'],
  };

  return (
    <Layout title="Priorities" side={site && (
      <>
        <div className="d-flex align-items-center justify-content-between mb-2">
          <div><div className="caption">Site</div><h2 style={{ fontSize: 20, letterSpacing: '-.02em' }}>{site}</h2></div>
          <button type="button" className="btn-close" aria-label="Close panel" onClick={() => setSite(null)} />
        </div>
        <div className="nv-tabs2" role="tablist">
          <button type="button" role="tab" aria-selected={tab === 'twin'} className={tab === 'twin' ? 'on' : ''} onClick={() => nav({ tab: 'twin' })}><Glyph name="twin" size={18} stroke={1.7} />Digital twin</button>
          <button type="button" role="tab" aria-selected={tab === 'site'} className={tab === 'site' ? 'on' : ''} onClick={() => nav({ tab: 'site' })}><Glyph name="network" size={18} stroke={1.7} />Site</button>
        </div>
        {tab === 'twin' ? <TwinPanel key={site} site={site} verdict={rows.find((r) => r.site_code === site)?.main_verdict} onToast={notify} /> : <ZonePanel key={site} level="site" id={site} onClose={() => setSite(null)} onToast={notify} />}
      </>
    )}>
      <div className="cvx">
        <div className="cvx-head"><h1>Priorities</h1></div>

        <section className="cvx-kpis" aria-label="What the ranked sites add up to">
          {kpis.map((x, k) => <Kpi key={x.key} x={x} k={k} on={x.key === 'network' && cause === 'network'}
            onPick={x.key === 'network' ? () => { setCause(cause === 'network' ? null : 'network'); setList('sites'); } : undefined} />)}
        </section>

        <section className={site ? 'cvx-stack' : 'cvx-grid'}>
          <article className="cvx-card" style={{ '--k': 1 }}>
            <div className="cvx-card-head">
              <h2>{LISTS[list][0]}<span className="cvx-h2-sub">{LISTS[list][1]}</span></h2>
              <div className="cvx-head-tools">
                {list === 'sites' && <Segmented size="sm" label="Rank by" value={rank} onChange={setRank} options={[['p', 'Impact'], ['tnd', 'Money']]} />}
                <Segmented size="sm" label="List" value={list} onChange={setList} options={[['sites', 'Sites'], ['customers', 'Customers'], ['segments', 'Segments']]} />
              </div>
            </div>
            {list === 'sites' ? (
              <Async q={sites} skeleton={<div className="cvx-card-body"><PrioritySitesSkeleton /></div>}>
                {(d) => {
                  const ranked = d.rows.map((r, i) => ({ ...r, rank: i + 1 }));
                  const shown = ranked.filter((r) => (!region || quadOf.get(r.site_code) === region) && (!cause || r.main_verdict === cause));
                  return (
                    <>
                      <div className="cvx-listbar">
                        {(region || cause) ? (
                          <>
                            {cause && <span className="cvx-chip"><i style={{ background: VERDICTS[cause]?.c }} />{VERDICTS[cause]?.label}<button type="button" aria-label="Show every cause" onClick={() => setCause(null)}>×</button></span>}
                            {region && <span className="cvx-chip"><i style={{ background: QUAD[region].c }} />{QUAD[region].short}<button type="button" aria-label="Show every group" onClick={() => setRegion(null)}>×</button></span>}
                            <span>{shown.length} of {ranked.length} sites</span>
                          </>
                        ) : <span>Open a site to compare its fixes in the digital twin</span>}
                        <How label="How is this ranked?" className="ms-auto">
                          {rank === 'p'
                            ? <p>By <b>impact</b>: the number of unhappy customers on the site (score below 65), counted twice when they are below 50, and raised when the site was degraded several of the last four weeks{d.rows.every((r) => r.rec == null) ? ' (not available yet: counted as nothing for now)' : ''}. Rule: <code>{d.rule}</code>.</p>
                            : <p>By <b>money at risk</b>: for each unhappy customer, a year of what they pay × their chance to leave × (1 + how bad their experience is), added up per site.</p>}
                          {d.action_note && <p>{d.action_note}</p>}
                        </How>
                      </div>
                      {d.rows.length === 0 ? <Empty>No site has customers below 65 with these filters.</Empty>
                        : shown.length ? <SortTable className="cvx-table" columns={site ? columns.filter((c) => c.key !== 'main_verdict') : columns} rows={shown} rowKey={(r) => r.site_code} selected={site} onRow={(r) => setSite(r.site_code)} hot={hot} onHover={setHot} />
                          : <Empty>No ranked site matches {[cause && VERDICTS[cause]?.label.toLowerCase(), region && `“${QUAD[region].short}”`].filter(Boolean).join(' and ')}.</Empty>}
                    </>
                  );
                }}
              </Async>
            ) : list === 'segments' ? (
              <Async q={segs} skeleton={<div className="cvx-card-body"><PriorityCustomersSkeleton /></div>}>
                {(d) => (
                  <>
                    <div className="cvx-listbar"><span>Open a segment to see its customers</span>
                      <How label="How is this ranked?" className="ms-auto"><p>{d.rule}. Segments come from the M5 model: they rank the chance of a technical contact next month, from the customer's contact history and line activity. Source: {d.source}.</p></How>
                    </div>
                    <SortTable className="cvx-table" columns={segCols} rows={d.rows} rowKey={(r) => r.segment} onRow={(r) => router.push(`/customers?segment=${r.segment}`)} />
                  </>
                )}
              </Async>
            ) : (
              <Async q={custs} skeleton={<div className="cvx-card-body"><PriorityCustomersSkeleton /></div>}>
                {(d) => (
                  <>
                    <div className="cvx-listbar"><span>Open a customer to see why, or <a href="/customers" onClick={(e) => { e.preventDefault(); router.push('/customers'); }}>the full list and export</a></span>
                      <How label="How is this ranked?" className="ms-auto"><p>A year of what the customer pays × their chance to leave × (1 + how bad their experience is). Rule: <code>P = value over 12 months × churn probability × (1 + gravity)</code>.</p></How>
                    </div>
                    <SortTable className="cvx-table" columns={custCols} rows={d.rows} rowKey={(r) => r.customer_ref} onRow={(r) => router.push(`/customers?ref=${r.customer_ref}`)} />
                  </>
                )}
              </Async>
            )}
          </article>

          <div className="cvx-col">
            <article className="cvx-card" style={{ '--k': 2 }}>
              <div className="cvx-card-head"><h2>Is it the network?</h2><span className="sub">{num(quad.data?.points?.length)} sites</span></div>
              <Async q={quad} skeleton={<div className="cvx-card-body"><QuadrantSkeleton /></div>}>
                {(d) => (
                  <>
                    <div className="cvx-card-body" style={{ paddingBottom: 4 }}>
                      <SiteScatter data={d} onPoint={(p) => setSite(p.site_code)} hot={hot || site} region={region} />
                    </div>
                    <div className="cvx-legend pick">
                      {['red_angry', 'green_angry', 'red_calm', 'green_calm'].map((q) => (
                        <button key={q} type="button" aria-pressed={region === q} className={region === q ? 'on' : ''} onClick={() => pickRegion(q)} title={QUAD[q].read}>
                          <span><i style={{ background: QUAD[q].c }} />{QUAD[q].label}</span><strong>{num(d.counts?.[q])}</strong>
                        </button>
                      ))}
                    </div>
                    <p className="cvx-chart-note" style={{ margin: '12px 18px 18px' }}>One point per site with at least 3 measured customers. Click a point to open the site, or a line to keep only those sites in the list.</p>
                  </>
                )}
              </Async>
            </article>

            {list === 'sites' && rows.length > 0 && (
              <article className="cvx-card" style={{ '--k': 3 }}>
                <div className="cvx-card-head"><h2>Why they are unhappy</h2><span className="sub">{num(unhappy)} customers</span></div>
                <Causes rows={rows} value={cause} onPick={(c) => { setCause(cause === c ? null : c); setList('sites'); }} />
              </article>
            )}
          </div>
        </section>

        <article className="cvx-card" style={{ '--k': 4 }}>
          <div className="cvx-card-head"><h2>Action plan</h2><span className="sub">A person moves each action; every change goes to the audit log</span></div>
          <div className="cvx-card-body"><PlanList full refreshKey={actionsKey} /></div>
        </article>
      </div>
      {toast}
    </Layout>
  );
}

// what to do on a ranked site: the twin's fix with what it buys, or the owner's step when the network is not the cause
const STEP = {
  device: ['Device or box offer', 'Commercial'],
  customer_side: ['Call back with a plan offer', 'Customer care'],
  low_usage: ['Usage offer', 'Marketing'],
  undetermined: ['Look closer first', 'not enough data for a cause'],
};
function NextStep({ r }) {
  const a = r.action;
  if (a === 'pending') return <span className="cvx-two"><b className="cvx-pending">Simulating…</b><small>digital twin</small></span>;
  if (a?.name) {
    const all = a.target && a.helped === a.target;
    // the same low–high range the twin panel shows; one number when the cases agree
    const lo = a.helped_low ?? a.helped; const hi = a.helped_high ?? a.helped;
    const span = lo === hi ? `${hi}` : `${lo}–${hi}`;
    const gain = a.helped == null ? 'simulated in the twin' : hi === 0 ? 'nobody back above 65' : all && lo === hi ? `lifts all ${a.target}` : `lifts ${span} of ${a.target}`;
    return (
      <span className="cvx-two" title={a.reason || ''}>
        <b>{a.name}</b>
        <small><span className={hi ? 'up' : ''}>{gain}</span>{a.cost_tnd != null && <> · {fmtK(a.cost_tnd)}{a.capex ? ' capex' : ''}</>}</small>
      </span>
    );
  }
  if (r.main_verdict === 'network') return <span className="cvx-two"><b>Open to simulate</b><small>{a?.reason ? 'no fix found' : 'beyond the top 50'}</small></span>;
  const [t, who] = STEP[r.main_verdict] || STEP.undetermined;
  return <span className="cvx-two"><b>{t}</b><small>{who}</small></span>;
}

/** Why the listed sites are unhappy, as the overview's "Who owns the problem?": a pill bar per probable cause. */
function Causes({ rows, value, onPick }) {
  const by = {};
  rows.forEach((r) => { const k = r.main_verdict || 'undetermined'; by[k] = by[k] || { n: 0, sites: 0 }; by[k].n += r.n || 0; by[k].sites += 1; });
  const order = Object.keys(VERDICTS).filter((k) => by[k]).sort((a, b) => by[b].n - by[a].n);
  const total = order.reduce((t, k) => t + by[k].n, 0) || 1;
  const max = Math.max(...order.map((k) => by[k].n), 1);
  return (
    <>
      <div className="cvx-owners">
        {order.map((k, i) => {
          const v = VERDICTS[k];
          return (
            <button key={k} type="button" className={`cvx-own${value && value !== k ? ' off' : ''}`} style={{ '--c': v.c, '--k': i }} aria-pressed={value === k}
              onClick={() => onPick(k)} title={`${v.label}: ${num(by[k].n)} unhappy customers on ${by[k].sites} sites`}>
              <Orb name={CAUSE_ORB[k]} size={38} grey={k === 'undetermined'} />
              <div style={{ flex: 1 }}>
                <div className="bar">
                  <i style={{ width: `${Math.max(2, (100 * by[k].n) / max)}%` }} />
                  <span><strong>{num(by[k].n)}</strong>{v.label}<em>· {by[k].sites} {by[k].sites > 1 ? 'sites' : 'site'}</em></span>
                  <b>{Math.round((100 * by[k].n) / total)} %</b>
                </div>
              </div>
            </button>
          );
        })}
      </div>
      {value && VERDICT_WHY[value] && <p className="cvx-chart-note" style={{ margin: '0 18px 18px' }}><b>{VERDICTS[value].label}:</b> {VERDICT_WHY[value]}</p>}
    </>
  );
}
