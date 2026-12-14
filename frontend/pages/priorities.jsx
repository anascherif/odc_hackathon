import { useMemo, useState } from 'react';
import { useRouter } from 'next/router';
import TwinPanel from '@/components/twin/TwinPanel';
import Layout from '@/components/layout/Layout';
import Segmented from '@/components/fx/Segmented';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { VERDICTS, VERDICT_WHY, num, prob, tnd } from '@/lib/format';
import ActionPlan from '@/components/lists/ActionPlan';
import { Async, Empty } from '@/components/ui/States';
import { PriorityCustomersSkeleton, PrioritySitesSkeleton, QuadrantSkeleton } from '@/components/ui/Skeleton';
import { ScoreChip, VerdictChip } from '@/components/ui/Chips';
import SortTable from '@/components/lists/SortTable';
import Quadrant, { QUADRANTS } from '@/components/charts/Quadrant';
import ZonePanel from '@/components/panels/ZonePanel';
import How from '@/components/ui/How';
import Glyph from '@/components/ui/Glyph';
import { useToast } from '@/components/ui/Toast';

export default function Priorities() {
  const { filters } = useFilters();
  const [rank, setRank] = useState('p');
  const [list, setList] = useState('sites');
  const sites = useApi('/priorities/sites', { ...filters, limit: 30, by: rank });
  const custs = useApi(list === 'customers' ? '/customers' : null, { ...filters, sort: 'priority', score_max: 65, limit: 15 });
  const segs = useApi(list === 'segments' ? '/priorities/segments' : null, filters);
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
  const [cause, setCause] = useState(null);

  const maxTnd = Math.max(0, ...(sites.data?.rows || []).map((r) => r.p_tnd || 0));
  const columns = [
    { key: 'rank', label: '#', num: true, sort: (r) => -r.rank, render: (r) => <span className="nv-rank" title={`Impact score P = ${r.p}`}>{r.rank}</span> },
    { key: 'site_code', label: 'Site', render: (r) => <><strong>{r.site_code}</strong><div className="caption">{r.ville}{r.gouvernorat ? `, ${r.gouvernorat}` : ''}</div></> },
    { key: 'n', label: 'Unhappy customers', num: true, render: (r) => <>{num(r.n)}<div className="caption">{r.g >= 1.5 ? 'most below 50' : 'mostly 50 to 65'}</div></> },
    { key: 'main_verdict', label: 'Probable cause', render: (r) => <><VerdictChip verdict={r.main_verdict} />{r.qos != null && <div className="caption">Network score {Math.round(r.qos)}</div>}</> },
    { key: 'action', label: 'Next step', sort: (r) => r.action?.cost_tnd ?? Infinity, render: (r) => <NextStep r={r} /> },
    { key: 'p_tnd', label: 'Money at risk', num: true, render: (r) => <span className="nv-money"><strong>{tnd(r.p_tnd)}</strong><i style={{ '--w': `${Math.round(100 * (r.p_tnd || 0) / (maxTnd || 1))}%` }} /></span> },
  ];
  const custCols = [
    { key: 'customer_ref', label: 'Customer', render: (r) => <><strong>{r.customer_ref}</strong><div className="caption">{r.ville}, {r.gouvernorat}</div></> },
    { key: 'global', label: 'Score', num: true, render: (r) => <><ScoreChip value={r.global} /><div className="caption">experience {r.qoe != null ? Math.round(r.qoe) : 'n.e.'}</div></> },
    { key: 'verdict', label: 'Problem and next step', render: (r) => <><VerdictChip verdict={r.verdict} /><div className="caption">{r.action}</div></> },
    { key: 'priority_tnd', label: 'Money at risk', num: true, render: (r) => <><strong>{tnd(r.priority_tnd)}</strong><div className="caption">{prob(r.churn_p)} may leave</div></> },
  ];
  const segCols = [
    { key: 'segment', label: 'Segment', render: (r) => <><strong>{r.segment.slice(0, 2)} · {r.name}</strong><div className="caption" title={r.who}>{r.action}</div></> },
    { key: 'customers', label: 'Customers', num: true, render: (r) => <><strong>{num(r.customers)}</strong><div className="caption">{num(r.measured)} measured</div></> },
    { key: 'share_below_65', label: 'Below 65', num: true, render: (r) => (r.share_below_65 == null ? 'n.e.' : `${r.share_below_65.toFixed(1)} %`) },
    { key: 'technical_risk', label: 'Technical contact next month', num: true, render: (r) => (r.technical_risk == null ? '—' : prob(r.technical_risk)) },
    { key: 'churn_expected', label: 'Expected churners', num: true, render: (r) => num(r.churn_expected) },
    { key: 'priority_tnd', label: 'Money at risk', num: true, render: (r) => <strong>{tnd(r.priority_tnd)}</strong> },
  ];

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
        {tab === 'twin' ? <TwinPanel key={site} site={site} onToast={notify} /> : <ZonePanel key={site} level="site" id={site} onClose={() => setSite(null)} onToast={notify} />}
      </>
    )}>

      <div className="row g-3">
        <div className={site ? 'col-12' : 'col-7 nv-prio-main'}>
          <div className="nv-box">
            <h2>
              <span className="icon">build</span>Fix first
              <div className="ms-auto d-flex gap-2">
                <Segmented label="List" value={list} onChange={setList} options={[['sites', 'Sites'], ['customers', 'Customers'], ['segments', 'Segments']]} />
                {list === 'sites' && <Segmented label="Rank by" value={rank} onChange={setRank} options={[['p', 'Most impact'], ['tnd', 'Most money at risk']]} />}
              </div>
            </h2>
            {list === 'sites' ? (
              <Async q={sites} skeleton={<PrioritySitesSkeleton />}>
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
                    <Causes rows={d.rows} value={cause} onPick={(c) => setCause(cause === c ? null : c)} />
                    {(region || cause) && (
                      <div className="nv-active-filters">
                        {cause && <span className="nv-fchip"><span className="nv-dot" style={{ background: VERDICTS[cause]?.c }} />{VERDICTS[cause]?.label || cause}<button type="button" aria-label="Show every cause" onClick={() => setCause(null)}><span className="icon">close</span></button></span>}
                        {region && <span className="nv-fchip"><span className="icon">scatter_plot</span>{QUADRANTS[region]}<button type="button" aria-label="Show every quadrant" onClick={() => setRegion(null)}><span className="icon">close</span></button></span>}
                        {region && <span className="caption">Sites with at least 3 measured customers</span>}
                      </div>
                    )}
                    {d.rows.length === 0 ? <Empty>No site has customers below 65 with these filters.</Empty> : (() => {
                      const ranked = d.rows.map((r, i) => ({ ...r, rank: i + 1 }));
                      const rows = ranked.filter((r) => (!region || quadOf.get(r.site_code) === region) && (!cause || r.main_verdict === cause));
                      return rows.length ? <SortTable columns={site ? columns.filter((c) => c.key !== 'main_verdict') : columns} rows={rows} rowKey={(r) => r.site_code} selected={site} onRow={(r) => setSite(r.site_code)} hot={hot} onHover={setHot} />
                        : <Empty>No ranked site matches {[cause && VERDICTS[cause]?.label.toLowerCase(), region && `“${QUADRANTS[region]}”`].filter(Boolean).join(' and ')}.</Empty>;
                    })()}
                    <div className="caption mt-2">Open a site to compare its fixes in the digital twin <span className="nv-keys-inline"><kbd className="nv-kbd">↑</kbd><kbd className="nv-kbd">↓</kbd> move <kbd className="nv-kbd">↵</kbd> open</span></div>
                  </>
                )}
              </Async>
            ) : list === 'segments' ? (
              <Async q={segs} skeleton={<PriorityCustomersSkeleton />}>
                {(d) => (
                  <>
                    <div className="nv-sum">
                      <span>Segments to target, the most money at risk first</span>
                      <How label="How is this ranked?" className="ms-auto"><p>{d.rule}. Segments come from the M5 model: they rank the chance of a technical contact next month, from the customer's contact history and line activity. Source: {d.source}.</p></How>
                    </div>
                    <SortTable columns={segCols} rows={d.rows} rowKey={(r) => r.segment} onRow={(r) => router.push(`/customers?segment=${r.segment}`)} />
                    <div className="caption mt-2">Open a segment to see its customers in the target list</div>
                  </>
                )}
              </Async>
            ) : (
              <Async q={custs} skeleton={<PriorityCustomersSkeleton />}>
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
            <Async q={quad} skeleton={<QuadrantSkeleton />}>
              {(d) => <Quadrant data={d} onPoint={(p) => setSite(p.site_code)} hot={hot || site} onHover={setHot} region={region} onRegion={(r) => { setRegion(r); setList('sites'); }} />}
            </Async>
            <div className="nv-qread">
              {[['red_angry', '#cd3c14', 'Weak network, unhappy customers', 'A network fix should help.'],
                ['green_angry', '#ff7900', 'Network fine, customers still unhappy', 'Look at devices and offers, not the radio.']].map(([q, c, t, s]) => (
                <button key={q} type="button" aria-pressed={region === q} className={region === q ? 'on' : ''} onClick={() => { setRegion(region === q ? null : q); setList('sites'); }}>
                  <span className="nv-dot" style={{ background: c, borderRadius: '50%' }} /><span><b>{t}</b> {s}</span><span className="nv-qread-n">{quad.data?.counts?.[q] ?? ''}</span>
                </button>
              ))}
            </div>
            <div className="caption mt-2">Each dot is a site with at least 3 measured customers. Click a dot to open it, or a line above to keep only those sites in the list.</div>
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

const fmtK = (v) => (v >= 1000 ? `${num(Math.round(v / 1000))}k TND` : tnd(v));
// what to do on a ranked site: the twin's fix with what it buys, or the owner's step when the network is not the cause
const STEP = {
  device: ['Device or box offer', 'Commercial'],
  customer_side: ['Call back with a plan offer', 'Customer care'],
  low_usage: ['Usage offer', 'Marketing'],
  undetermined: ['Look closer first', 'not enough data for a cause'],
};
function NextStep({ r }) {
  const a = r.action;
  if (a?.name) {
    const all = a.target && a.helped === a.target;
    // the same low–high range the twin panel shows; one number when the cases agree
    const lo = a.helped_low ?? a.helped; const hi = a.helped_high ?? a.helped;
    const span = lo === hi ? `${hi}` : `${lo}–${hi}`;
    const gain = a.helped == null ? 'simulated in the twin' : hi === 0 ? 'nobody back above 65' : all && lo === hi ? `lifts all ${a.target}` : `lifts ${span} of ${a.target}`;
    return (
      <span className="nv-fixname" title={a.reason || ''}>
        {a.name}
        <small><span className={hi ? 'up' : ''}>{gain}</span>{a.cost_tnd != null && <> · {fmtK(a.cost_tnd)}{a.capex ? ' capex' : ''}</>}</small>
      </span>
    );
  }
  if (r.main_verdict === 'network') return <span className="nv-fixname">Open to simulate<small>{a?.reason ? 'no fix found' : 'beyond the top 50'}</small></span>;
  const [t, who] = STEP[r.main_verdict] || STEP.undetermined;
  return <span className="nv-fixname soft">{t}<small>{who}</small></span>;
}

// why the listed sites are unhappy: unhappy customers by probable cause, a click keeps one cause
function Causes({ rows, value, onPick }) {
  const by = {};
  rows.forEach((r) => { const k = r.main_verdict || 'undetermined'; by[k] = by[k] || { n: 0, sites: 0 }; by[k].n += r.n || 0; by[k].sites += 1; });
  const order = Object.keys(VERDICTS).filter((k) => by[k]);
  const total = order.reduce((t, k) => t + by[k].n, 0) || 1;
  return (
    <div className="nv-causes" role="group" aria-label="Keep one probable cause">
      <div className="nv-causes-t">Why they are unhappy <span className="caption">share of unhappy customers by probable cause · click to keep one</span></div>
      <div className="nv-causes-bar" aria-hidden="true">
        {order.map((k) => <i key={k} className={value && value !== k ? 'off' : ''} style={{ flexGrow: by[k].n, background: VERDICTS[k].c }} />)}
      </div>
      <div className="nv-causes-keys">
        {order.map((k) => (
          <button key={k} type="button" aria-pressed={value === k} className={value === k ? 'on' : ''} onClick={() => onPick(k)}>
            <span className="nv-dot" style={{ background: VERDICTS[k].c }} />{VERDICTS[k].label}
            <b>{Math.round((100 * by[k].n) / total)} %</b><span className="caption">{by[k].sites} {by[k].sites > 1 ? 'sites' : 'site'}</span>
          </button>
        ))}
      </div>
      <dl className="nv-cause-why">
        {order.filter((k) => !value || value === k).map((k) => (
          <div key={k}>
            <dt><span className="nv-dot" style={{ background: VERDICTS[k].c }} />{VERDICTS[k].label}</dt>
            <dd>{VERDICT_WHY[k]}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
