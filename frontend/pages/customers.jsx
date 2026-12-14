import { useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/router';
import Layout from '@/components/layout/Layout';
import Segmented from '@/components/fx/Segmented';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { VERDICTS, VERDICT_WHY, num, prob, tnd } from '@/lib/format';
import { Async, Empty } from '@/components/ui/States';
import { Bone, CustomersSkeleton } from '@/components/ui/Skeleton';
import { ScoreChip, VerdictChip } from '@/components/ui/Chips';
import CustomerCard from '@/components/panels/CustomerCard';
import ExportDialog from '@/components/ui/ExportDialog';
import { useToast } from '@/components/ui/Toast';
import { revealRow } from '@/components/lists/SortTable';
import How from '@/components/ui/How';

const SORTS = [['priority', 'Money at risk'], ['score', 'Lowest score'], ['churn', 'Most likely to leave'], ['value', 'Highest value']];
// short names for the ready-made lists; the full definition stays in the tooltip
const SHORT = { high_value_device: 'High value, device problem', half_speed: 'Getting under half their speed', score_drop: 'Score fell 15 points or more',
  bad_start: 'New, with a bad start', silent: 'Unhappy but silent' };
const PRESET_ICONS = { high_value_device: 'workspace_premium', half_speed: 'speed', score_drop: 'trending_down', bad_start: 'fiber_new', silent: 'volume_off' };
const PAGE = 50;
const SCOPE_KEYS = ['region', 'district', 'gov', 'deleg', 'imada', 'site', 'q'];

export default function Customers() {
  const router = useRouter();
  const { filters, meta } = useFilters();
  const { ref, preset = '', sort = 'priority', page = '0', label } = router.query;
  // filters the assistant can set (same definitions as its population tool)
  const agentScope = Object.fromEntries(['value', 'churn_risk', 'max_qoe', 'silent'].filter((k) => router.query[k]).map((k) => [k, router.query[k]]));
  // ready-made lists and the assistant's populations carry their own definition: no extra "below 65" cut by default
  const below = router.query.below ?? (Object.keys(agentScope).length || preset ? '0' : '1');
  const scope = Object.fromEntries(SCOPE_KEYS.filter((k) => router.query[k]).map((k) => [k, router.query[k]]));
  const params = { ...filters, ...scope, ...agentScope, preset, sort, score_max: below === '1' ? 65 : undefined, state: below === '1' && !filters.state ? 'measured' : filters.state || undefined, limit: PAGE, offset: Number(page) * PAGE };
  const q = useApi(router.isReady ? '/customers' : null, params);
  const [exporting, setExporting] = useState(false);
  const [toast, setToast] = useToast();

  const nav = (patch) => router.replace({ pathname: '/customers', query: Object.fromEntries(Object.entries({ ...router.query, ...patch }).filter(([, v]) => v !== undefined && v !== '')) }, undefined, { shallow: true });
  const presets = meta?.presets || [];
  const tbody = useRef(null);

  // j / k or ↓ / ↑ walk the list with the card open; Esc closes the card; [ and ] turn the page
  const rows = q.data?.rows;
  useEffect(() => {
    const onKey = (e) => {
      if (/input|textarea|select/i.test(e.target.tagName) || e.metaKey || e.ctrlKey || e.altKey || document.querySelector('.nv-backdrop')) return;
      if (e.key === 'Escape' && ref) { nav({ ref: undefined }); return; }
      if ((e.key === '[' || e.key === ']') && q.data) {
        const pg = Number(page) + (e.key === ']' ? 1 : -1);
        if (pg >= 0 && pg * PAGE < q.data.total) nav({ page: String(pg), ref: undefined });
        return;
      }
      const step = { j: 1, ArrowDown: 1, k: -1, ArrowUp: -1 }[e.key];
      if (!step || !rows?.length) return;
      // arrows still scroll the page until a customer is open or the list has focus
      if (e.key.startsWith('Arrow') && !ref && !tbody.current?.contains(document.activeElement)) return;
      e.preventDefault();
      const i = rows.findIndex((r) => r.customer_ref === ref);
      const next = rows[Math.min(rows.length - 1, Math.max(0, i < 0 ? 0 : i + step))];
      nav({ ref: next.customer_ref });
      revealRow(tbody.current?.querySelector(`tr[data-key="${next.customer_ref}"]`));
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });
  const { limit, offset, ...exportFilters } = params;

  return (
    <Layout title="Customers" side={ref && <CustomerCard key={ref} customerRef={ref} onClose={() => nav({ ref: undefined })} onToast={setToast} />}>
      <div className="nv-lists" role="group" aria-label="Target lists">
        <button type="button" className={`nv-list${!preset ? ' on' : ''}`} onClick={() => nav({ preset: undefined, page: undefined })}>
          <span className="icon">groups</span><span>All customers<small>Every customer, filtered by the bar above</small></span>
        </button>
        {!meta && Array.from({ length: 5 }, (_, i) => (
          <div key={`sk${i}`} className="nv-list" aria-hidden="true" style={{ display: 'grid', gap: 9, alignContent: 'start' }}>
            <Bone w={16} h={16} r={5} /><Bone w="75%" h={13} /><Bone w="90%" h={10} /><Bone w="60%" h={10} />
          </div>
        ))}
        {presets.map((p) => (
          <button key={p.id} type="button" title={p.name} className={`nv-list${preset === p.id ? ' on' : ''}`} onClick={() => nav({ preset: p.id, page: undefined })}>
            <span className="icon">{PRESET_ICONS[p.id] || 'list'}</span><span>{SHORT[p.id] || p.name}<small>{p.action}</small></span>
          </button>
        ))}
      </div>

      <div className="d-flex align-items-center gap-3 mb-3 flex-wrap">
        <Segmented label="Rank by" value={sort} onChange={(v) => nav({ sort: v, page: undefined })} options={SORTS} />
        <label className="form-check mb-0">
          <input className="form-check-input" type="checkbox" checked={below === '1'} onChange={(e) => nav({ below: e.target.checked ? '1' : '0', page: undefined })} />
          <span>Only unhappy customers (score below 65)</span>
        </label>
        {Object.keys(agentScope).length > 0 && (
          <span className="nv-chip" style={{ '--c': '#b39ddb' }} title="Set by the assistant">
            <span className="icon" style={{ fontSize: 15 }}>auto_awesome</span>
            {[agentScope.value === 'high' && 'high value', agentScope.churn_risk === 'high' && 'high churn risk', agentScope.silent && 'silent sufferers', agentScope.max_qoe && `QoE < ${agentScope.max_qoe}`].filter(Boolean).join(' · ')}
            <button type="button" aria-label="Remove" className="btn-link btn p-0" style={{ color: 'inherit' }} onClick={() => nav({ value: undefined, churn_risk: undefined, max_qoe: undefined, silent: undefined, page: undefined })}><span className="icon" style={{ fontSize: 15 }}>close</span></button>
          </span>
        )}
        {Object.keys(scope).length > 0 && (
          <span className="nv-chip" style={{ '--c': '#ff7900' }}>
            <span className="icon" style={{ fontSize: 15 }}>location_on</span>{label || Object.values(scope).join(' · ')}
            <button type="button" aria-label="Remove zone" className="btn-link btn p-0" style={{ color: 'inherit' }} onClick={() => nav({ region: undefined, district: undefined, gov: undefined, deleg: undefined, imada: undefined, site: undefined, q: undefined, label: undefined, page: undefined })}><span className="icon" style={{ fontSize: 15 }}>close</span></button>
          </span>
        )}
        <div className="ms-auto">
          <button type="button" className="btn btn-primary" onClick={() => setExporting(true)} disabled={!q.data?.total}><span className="icon">download</span>Export list</button>
        </div>
      </div>

      <Async q={q} skeleton={<CustomersSkeleton />}>
        {(d) => (
          <>
            <div className="nv-sum">
              <span><b>{num(d.total)}</b> customers{d.preset ? <> · {d.preset.name.charAt(0).toLowerCase() + d.preset.name.slice(1)}</> : null}</span>
              {d.preset && <span className="nv-sum-act">Suggested action: <b>{d.preset.action}</b></span>}
              <How label="What do the problems mean?" className="ms-auto">
                <dl className="nv-cause-why">
                  {Object.keys(VERDICT_WHY).map((k) => (
                    <div key={k}><dt><span className="nv-dot" style={{ background: VERDICTS[k].c }} />{VERDICTS[k].label}</dt><dd>{VERDICT_WHY[k]}</dd></div>
                  ))}
                </dl>
              </How>
              <How label={sort === 'priority' ? 'How is money at risk calculated?' : 'How is this sorted?'}>
                {sort === 'priority'
                  ? <p>A year of what the customer pays × their chance to leave in the coming months × (1 + how bad their experience is: 0 above 80, 0.5 from 65, 1 from 50, 2 below 50). Rule: <code>{d.rule}</code>.</p>
                  : <p>Sorted by {SORTS.find((x) => x[0] === sort)?.[1].toLowerCase()}. “Money at risk” stays visible on each row.</p>}
                <p>The score is out of 100: 0.4 × behaviour + 0.2 × network + 0.4 × experience. “n.e.” means not evaluated: the experience is not measured yet.</p>
              </How>
            </div>
            {d.rows.length === 0 ? <Empty title="No customer matches" icons={['person_search', 'search_off', 'filter_alt']}>Untick “Only unhappy customers” or clear a filter.</Empty> : (
              <div className="nv-tablebox">
                <div className="nv-scroll">
                  <table className="nv-table">
                    <thead><tr>
                      <th>Customer</th><th>Where</th><th className="num">Score</th><th>Problem and next step</th><th className="num">Money at risk</th>
                    </tr></thead>
                    <tbody ref={tbody}>
                      {d.rows.map((r) => (
                        <tr key={r.customer_ref} data-key={r.customer_ref} tabIndex={0} aria-selected={ref === r.customer_ref} className={`click${ref === r.customer_ref ? ' selected' : ''}`}
                          onClick={() => nav({ ref: r.customer_ref })} onKeyDown={(e) => e.key === 'Enter' && nav({ ref: r.customer_ref })}>
                          <td className="text-nowrap"><strong>{r.customer_ref}</strong><div className="caption">{r.offer_name}</div></td>
                          <td>{r.ville}<div className="caption">{r.gouvernorat}</div></td>
                          <td className="num">
                            <ScoreChip value={r.global} state={r.state} />
                            <div className="caption nv-subscores" title="Experience (QoE) and network (QoS) scores">experience {r.qoe != null ? Math.round(r.qoe) : 'n.e.'} · network {r.qos != null ? Math.round(r.qos) : 'n.e.'}</div>
                          </td>
                          <td>
                            <div className="nv-problem"><VerdictChip verdict={r.verdict} />{r.owner && <span className="caption">{r.owner}</span>}</div>
                            <div className="nv-next">{r.action || (r.state === 'measured' && r.global >= 65 ? 'No action needed' : '—')}</div>
                          </td>
                          <td className="num"><strong>{tnd(r.priority_tnd)}</strong><div className="caption">{r.churn_p != null ? `${prob(r.churn_p)} may leave` : ''}</div></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
            <div className="nv-keys mt-2"><kbd className="nv-kbd">j</kbd><kbd className="nv-kbd">k</kbd>&nbsp;next / previous customer · <kbd className="nv-kbd">[</kbd><kbd className="nv-kbd">]</kbd>&nbsp;page · <kbd className="nv-kbd">esc</kbd>&nbsp;close the card</div>
            {d.total > PAGE && (
              <div className="d-flex align-items-center gap-2 mt-3">
                <button type="button" className="btn btn-sm btn-outline-secondary" disabled={Number(page) === 0} onClick={() => nav({ page: String(Number(page) - 1) })}><span className="icon">chevron_left</span>Previous</button>
                <span className="caption">{Number(page) * PAGE + 1}–{Math.min(d.total, (Number(page) + 1) * PAGE)} of {num(d.total)}</span>
                <button type="button" className="btn btn-sm btn-outline-secondary" disabled={(Number(page) + 1) * PAGE >= d.total} onClick={() => nav({ page: String(Number(page) + 1) })}>Next<span className="icon">chevron_right</span></button>
              </div>
            )}
          </>
        )}
      </Async>
      {exporting && <ExportDialog name={preset || 'target_list'} filters={exportFilters} sort={sort} onClose={() => setExporting(false)} onDone={(n) => setToast(`${n} customers exported`)} />}
      {toast}
    </Layout>
  );
}
