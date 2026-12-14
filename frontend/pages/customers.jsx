import { useEffect, useMemo, useRef, useState } from 'react';
import { useRouter } from 'next/router';
import Layout from '@/components/layout/Layout';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { VERDICTS, isNum } from '@/lib/format';
import { Async } from '@/components/ui/States';
import { CustomersSkeleton } from '@/components/ui/Skeleton';
import CustomerDetail from '@/components/panels/CustomerDetail';
import ExportDialog from '@/components/ui/ExportDialog';
import { useToast } from '@/components/ui/Toast';
import { FAMILY, customerTags, money, segmentName, shortDate } from '@/components/crm/customer';
import { Avatar, Checkbox, FilterMenu, Icon, SegmentBar, SlidingNumber, Sparkline, Tag, avatarFor, ownerAvatar } from '@/components/crm/Crm';

const SORTS = [['priority', 'Money at risk'], ['score', 'Lowest score'], ['churn', 'Most likely to leave'], ['value', 'Highest value']];
const OWNERS = [['', 'All teams'], ['network', 'Radio team', 'Network problem'], ['device', 'Commercial', 'Device problem'],
  ['customer_side', 'Customer care', 'Customer-side problem'], ['undetermined', 'Nobody yet', 'Undetermined']];
const SCORES = [['1', 'Below 65', 'Only unhappy customers'], ['0', 'Everyone']];
const LINES = [['', 'All lines'], ['mobile', 'Mobile'], ['maxbox', 'Maxbox']];
// short names for the ready-made lists; the full definition stays in the tooltip
const SHORT = { high_value_device: 'High value, device problem', half_speed: 'Under half their speed', score_drop: 'Score fell 15+',
  bad_start: 'New, bad start', silent: 'Unhappy but silent' };
const PAGE = 50;
const SCOPE_KEYS = ['region', 'district', 'gov', 'deleg', 'imada', 'site', 'q', 'segment'];
const COLUMNS = [
  ['name', 'Customers', ''], ['plan', 'Plan & Segment', ''], ['owner', 'Problem Owner', ''], ['contacts', 'Contacts', 'end'],
  ['money', 'Money at Risk', 'end'], ['score', 'Score', 'end'], ['churn', 'Churn Risk', 'end'], ['trend', 'Behaviour Trend', 'center'],
  ['last', 'Last Contact', ''], ['action', 'Action', 'center'],
];

function Row({ r, k, selected, active, onToggle, onOpen }) {
  const v = r.verdict ? VERDICTS[r.verdict] || VERDICTS.undetermined : null;
  const tags = customerTags(r);
  const shown = tags.slice(0, 2);
  const lc = r.last_contact;
  const sc = isNum(r.global) ? r.global : null;
  return (
    <div role="row" tabIndex={0} data-key={r.customer_ref} data-active={active || selected} aria-selected={active} className="crm-tr" style={{ '--r': k }}
      onClick={onOpen} onKeyDown={(e) => e.key === 'Enter' && onOpen()}>
      <div role="cell" className="crm-td">
        <span className="crm-name"><Checkbox checked={selected} onChange={onToggle} label={`Select ${r.customer_ref}`} />
          <span className="who"><Avatar src={avatarFor(r.customer_ref)} />{r.customer_ref}</span></span>
      </div>
      <div role="cell" className="crm-td">
        <span className="crm-tags">
          {shown.map(([t, tone, title]) => <Tag key={t} tone={tone} title={title}>{t}</Tag>)}
          {tags.length > 2 && <Tag tone="neutral" size="sm" title={tags.slice(2).map((x) => x[0]).join(', ')}>+{tags.length - 2}</Tag>}
        </span>
      </div>
      <div role="cell" className="crm-td">
        {v ? <span className="crm-owner" title={`Probable ${v.label.toLowerCase()} problem. Next step: ${r.action || 'none proposed'}`}><Avatar src={ownerAvatar(v.owner, r.customer_ref)} />{v.owner === '—' ? 'Nobody yet' : v.owner}</span>
          : <span className="crm-last none">No problem found</span>}
      </div>
      <div role="cell" className="crm-td end">{r.contacts ?? 0}</div>
      <div role="cell" className="crm-td end"><span className="crm-cur">TND</span>{money(r.priority_tnd)}</div>
      <div role="cell" className="crm-td end">
        <span className="crm-prob" title={`Score ${sc == null ? 'not evaluated' : Math.round(sc)}: experience ${isNum(r.qoe) ? Math.round(r.qoe) : 'n.e.'}, network ${isNum(r.qos) ? Math.round(r.qos) : 'n.e.'}, behaviour ${isNum(r.behaviour) ? Math.round(r.behaviour) : 'n.e.'}`}>
          <SegmentBar percent={sc ?? 0} label="Score out of 100" className="w74" /><span className="n">{sc == null ? 'n.e.' : Math.round(sc)}</span>
        </span>
      </div>
      <div role="cell" className="crm-td end">{isNum(r.churn_p) ? `${Math.round(r.churn_p * 100)}%` : '—'}</div>
      <div role="cell" className="crm-td center"><Sparkline values={r.trend} title="Behaviour score each month, January to November (bright at 65 and above)" /></div>
      <div role="cell" className="crm-td">
        {lc ? <span className="crm-last"><Icon name="calendar" size={14} /><span className="tnum">{shortDate(lc.date)}</span><span className="div" aria-hidden="true" />{FAMILY[lc.family] || lc.family}</span>
          : <span className="crm-last none"><Icon name="calendar" size={14} />No contact</span>}
      </div>
      <div role="cell" className="crm-td center" onClick={(e) => e.stopPropagation()}>
        <button type="button" className={`crm-btn ghost icon-sm${active ? ' on' : ''}`} aria-label={`Open ${r.customer_ref} details`} onClick={onOpen}><Icon name="dots-horizontal" /></button>
      </div>
    </div>
  );
}

function csvOf(rows) {
  const cols = [['customer_ref', 'Customer'], ['product', 'Line'], ['offer_name', 'Plan'], ['ville', 'Town'], ['gouvernorat', 'Governorate'], ['global', 'Score'],
    ['qoe', 'QoE'], ['qos', 'QoS'], ['behaviour', 'Behaviour'], ['verdict', 'Problem'], ['owner', 'Owner'], ['action', 'Next step'], ['churn_p', 'Churn probability'], ['priority_tnd', 'Money at risk (TND)']];
  const esc = (x) => (x == null ? '' : /[",\n]/.test(String(x)) ? `"${String(x).replace(/"/g, '""')}"` : String(x));
  return [cols.map((c) => c[1]).join(','), ...rows.map((r) => cols.map(([k]) => esc(typeof r[k] === 'number' ? Math.round(r[k] * 1000) / 1000 : r[k])).join(','))].join('\n');
}

export default function Customers() {
  const router = useRouter();
  const { filters, meta, setFilter, reset } = useFilters();
  const { ref, preset = '', sort = 'priority', page = '0', label } = router.query;
  // filters the assistant can set (same definitions as its population tool)
  const agentScope = Object.fromEntries(['value', 'churn_risk', 'max_qoe', 'silent'].filter((k) => router.query[k]).map((k) => [k, router.query[k]]));
  // ready-made lists and the assistant's populations carry their own definition: no extra "below 65" cut by default
  const below = router.query.below ?? (Object.keys(agentScope).length || preset ? '0' : '1');
  const scope = Object.fromEntries(SCOPE_KEYS.filter((k) => router.query[k]).map((k) => [k, router.query[k]]));
  // the Owner pill belongs to this list (in its URL), so it never narrows the other pages; a Verdict set
  // from the filter bar still applies until its chip is removed
  const verdict = router.query.verdict || filters.verdict || '';
  const params = { ...filters, verdict: verdict || undefined, ...scope, ...agentScope, preset, sort, score_max: below === '1' ? 65 : undefined, state: below === '1' && !filters.state ? 'measured' : filters.state || undefined, limit: PAGE, offset: Number(page) * PAGE };
  const q = useApi(router.isReady ? '/customers' : null, params);
  const [exporting, setExporting] = useState(false);
  const [picked, setPicked] = useState({});
  const [toast, setToast] = useToast();
  const scroller = useRef(null);

  const nav = (patch) => router.replace({ pathname: '/customers', query: Object.fromEntries(Object.entries({ ...router.query, ...patch }).filter(([, v]) => v !== undefined && v !== '')) }, undefined, { shallow: true });
  const presets = meta?.presets || [];
  const rows = q.data?.rows;
  const total = q.data?.total;
  const pageNo = Number(page);
  // filters set elsewhere (offer, governorate, segment...) that this toolbar has no pill for
  const other = ['offer', 'gov', 'state', 'is_new', 'segment'].filter((k) => filters[k]);

  const pickedRows = useMemo(() => Object.values(picked), [picked]);
  const visibleRefs = rows?.map((r) => r.customer_ref) || [];
  const selVisible = visibleRefs.filter((x) => picked[x]).length;
  const allSel = visibleRefs.length > 0 && selVisible === visibleRefs.length;
  const toggle = (r) => setPicked((p) => { const n = { ...p }; if (n[r.customer_ref]) delete n[r.customer_ref]; else n[r.customer_ref] = r; return n; });
  const toggleAll = () => setPicked((p) => { const n = { ...p }; rows.forEach((r) => { if (allSel) delete n[r.customer_ref]; else n[r.customer_ref] = r; }); return n; });
  const sums = useMemo(() => {
    if (!rows?.length) return null;
    const sc = rows.filter((r) => isNum(r.global));
    return { money: rows.reduce((s, r) => s + (r.priority_tnd || 0), 0), score: sc.length ? sc.reduce((s, r) => s + r.global, 0) / sc.length : null };
  }, [rows]);

  const exportPicked = () => {
    const blob = new Blob([csvOf(pickedRows)], { type: 'text/csv;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `customers-selected-${pickedRows.length}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
    setToast(`${pickedRows.length} customers exported`);
  };

  // j / k or ↓ / ↑ walk the list with the detail open; [ and ] turn the page
  useEffect(() => {
    const onKey = (e) => {
      if (/input|textarea|select/i.test(e.target.tagName) || e.metaKey || e.ctrlKey || e.altKey || document.querySelector('.nv-backdrop')) return;
      if ((e.key === '[' || e.key === ']') && q.data) {
        const pg = pageNo + (e.key === ']' ? 1 : -1);
        if (pg >= 0 && pg * PAGE < q.data.total) nav({ page: String(pg), ref: undefined });
        return;
      }
      const step = { j: 1, ArrowDown: 1, k: -1, ArrowUp: -1 }[e.key];
      if (!step || !rows?.length) return;
      if (e.key.startsWith('Arrow') && !ref && !scroller.current?.contains(document.activeElement)) return;
      e.preventDefault();
      const i = rows.findIndex((r) => r.customer_ref === ref);
      const next = rows[Math.min(rows.length - 1, Math.max(0, i < 0 ? 0 : i + step))];
      nav({ ref: next.customer_ref });
      scroller.current?.querySelector(`[data-key="${next.customer_ref}"]`)?.scrollIntoView({ block: 'nearest' });
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });
  const { limit, offset, ...exportFilters } = params;
  const presetInfo = presets.find((p) => p.id === preset);

  return (
    <Layout title="Customers" filters={false} mainClass="crm-host">
      <section className="crm crm-page">
        <div className="crm-toolbar">
          <div className="l">
            <FilterMenu label="List" value={preset} options={[['', 'All customers'], ...presets.map((x) => [x.id, SHORT[x.id] || x.name, `${x.name}. Next step: ${x.action}`])]} onChange={(v) => nav({ preset: v || undefined, page: undefined })} />
            <FilterMenu label="Sort by" value={sort} options={SORTS} onChange={(v) => nav({ sort: v, page: undefined })} />
            <FilterMenu label="Owner" value={verdict} options={OWNERS} onChange={(v) => { if (filters.verdict) setFilter('verdict', ''); nav({ verdict: v || undefined, page: undefined }); }} />
            <FilterMenu label="Score" value={below} options={SCORES} onChange={(v) => nav({ below: v, page: undefined })} />
            <FilterMenu label="Line" value={filters.product || ''} options={LINES} onChange={(v) => { setFilter('product', v); nav({ page: undefined }); }} />
            {Object.keys(scope).length > 0 && (
              <span className="crm-chip"><span className="icon">location_on</span>{label || Object.entries(scope).map(([k, x]) => (k === 'segment' ? `${x.slice(0, 2)} ${segmentName(x)}` : x)).join(' · ')}
                <button type="button" aria-label="Remove the place" onClick={() => nav({ region: undefined, district: undefined, gov: undefined, deleg: undefined, imada: undefined, site: undefined, q: undefined, segment: undefined, label: undefined, page: undefined })}><Icon name="x" /></button></span>
            )}
            {Object.keys(agentScope).length > 0 && (
              <span className="crm-chip" title="Set by the assistant"><span className="icon">auto_awesome</span>
                {[agentScope.value === 'high' && 'High value', agentScope.churn_risk === 'high' && 'high churn risk', agentScope.silent && 'silent sufferers', agentScope.max_qoe && `QoE < ${agentScope.max_qoe}`].filter(Boolean).join(' · ')}
                <button type="button" aria-label="Remove" onClick={() => nav({ value: undefined, churn_risk: undefined, max_qoe: undefined, silent: undefined, page: undefined })}><Icon name="x" /></button></span>
            )}
            {other.length > 0 && (
              <span className="crm-chip" title={other.map((k) => `${k}: ${filters[k]}`).join(', ')}>{other.length} more {other.length === 1 ? 'filter' : 'filters'}
                <button type="button" aria-label="Clear the filters" onClick={() => { reset(); nav({ page: undefined }); }}><Icon name="x" /></button></span>
            )}
          </div>
          <div className="r">
            {presetInfo && <span className="crm-chip next" title="Suggested action for this list"><Icon name="target-03" />{presetInfo.action}</span>}
            <button type="button" className="crm-btn secondary sm" disabled={!total} onClick={() => (pickedRows.length ? exportPicked() : setExporting(true))}>
              <Icon name="share" />{pickedRows.length ? `Export ${pickedRows.length} selected` : 'Export'}
            </button>
          </div>
        </div>

        <div className="crm-tablebox">
          <div className="crm-scroll" ref={scroller}>
            <Async q={q} skeleton={<CustomersSkeleton />}>
              {(d) => (
                <div role="table" aria-label="Customers" className="crm-table">
                  <div role="rowgroup" style={{ display: 'contents' }}>
                    <div role="row" className="crm-tr">
                      {COLUMNS.map(([k, l, cls]) => (
                        <div key={k} role="columnheader" className={`crm-th ${cls}`}>
                          {k === 'name' ? <span className="crm-name"><Checkbox checked={allSel ? true : selVisible ? 'indeterminate' : false} onChange={toggleAll} label="Select every customer on this page" />{l}</span> : l}
                        </div>
                      ))}
                    </div>
                  </div>
                  <div role="rowgroup" className="crm-body" style={{ display: 'contents' }}>
                    {d.rows.map((r, k) => (
                      <Row key={`${pageNo}-${r.customer_ref}`} r={r} k={k} selected={!!picked[r.customer_ref]} active={ref === r.customer_ref}
                        onToggle={() => toggle(r)} onOpen={() => nav({ ref: r.customer_ref })} />
                    ))}
                    {d.rows.length === 0 && <div role="row" className="crm-tr"><div role="cell" className="crm-empty">No customer matches the current filters. Set Score to Everyone, or clear a filter.</div></div>}
                  </div>
                </div>
              )}
            </Async>
          </div>
          <footer className="crm-foot">
            <div><SlidingNumber value={total} /><span className="k">Customers in view</span>{pickedRows.length > 0 && <span className="k">· {pickedRows.length} selected</span>}</div>
            <div><span className="k">Money at risk, this page</span>{sums ? <>TND {money(sums.money)}</> : '—'}</div>
            <div><span className="k">Average score, this page</span>{sums?.score != null ? Math.round(sums.score) : '—'}</div>
            <div className="pager">
              <span className="k">{total ? `${(pageNo * PAGE + 1).toLocaleString('en-US')}–${Math.min(total, (pageNo + 1) * PAGE).toLocaleString('en-US')} of ${total.toLocaleString('en-US')}` : ''}</span>
              <span className="btns">
                <button type="button" className="crm-btn secondary icon-sm" aria-label="Previous page" disabled={pageNo === 0} onClick={() => nav({ page: String(pageNo - 1), ref: undefined })}><Icon name="chevron-down" style={{ transform: 'rotate(90deg)' }} /></button>
                <button type="button" className="crm-btn secondary icon-sm" aria-label="Next page" disabled={!total || (pageNo + 1) * PAGE >= total} onClick={() => nav({ page: String(pageNo + 1), ref: undefined })}><Icon name="chevron-down" style={{ transform: 'rotate(-90deg)' }} /></button>
              </span>
            </div>
          </footer>
        </div>
      </section>
      <CustomerDetail customerRef={ref} onClose={() => nav({ ref: undefined })} onToast={setToast} />
      {exporting && <ExportDialog name={preset || 'target_list'} filters={exportFilters} sort={sort} onClose={() => setExporting(false)} onDone={(n) => setToast(`${n} customers exported`)} />}
      {toast}
    </Layout>
  );
}
