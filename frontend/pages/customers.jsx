import { useState } from 'react';
import { useRouter } from 'next/router';
import Layout from '@/components/layout/Layout';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { num, prob, tnd } from '@/lib/format';
import { Async, Empty } from '@/components/ui/States';
import { ScoreChip, VerdictChip } from '@/components/ui/Chips';
import CustomerCard from '@/components/panels/CustomerCard';
import ExportDialog from '@/components/ui/ExportDialog';
import { useToast } from '@/components/ui/Toast';

const SORTS = [['priority', 'Priority'], ['score', 'Lowest score'], ['churn', 'Churn risk'], ['value', 'Value']];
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
  const { limit, offset, ...exportFilters } = params;

  return (
    <Layout title="Customers" side={ref && <CustomerCard key={ref} customerRef={ref} onClose={() => nav({ ref: undefined })} onToast={setToast} />}>
      <div className="nv-lists" role="group" aria-label="Target lists">
        <button type="button" className={`nv-list${!preset ? ' on' : ''}`} onClick={() => nav({ preset: undefined, page: undefined })}>
          <span className="icon">groups</span><span>All customers</span>
        </button>
        {presets.map((p) => (
          <button key={p.id} type="button" title={`Action: ${p.action}`} className={`nv-list${preset === p.id ? ' on' : ''}`} onClick={() => nav({ preset: p.id, page: undefined })}>
            <span className="icon">{PRESET_ICONS[p.id] || 'list'}</span><span>{p.name}</span>
          </button>
        ))}
      </div>

      <div className="d-flex align-items-center gap-3 mb-3 flex-wrap">
        <div className="nv-seg" role="group" aria-label="Rank by">
          {SORTS.map(([v, l]) => <button key={v} type="button" className={sort === v ? 'on' : ''} onClick={() => nav({ sort: v, page: undefined })}>{l}</button>)}
        </div>
        <label className="form-check mb-0">
          <input className="form-check-input" type="checkbox" checked={below === '1'} onChange={(e) => nav({ below: e.target.checked ? '1' : '0', page: undefined })} />
          <span>Only measured customers below 65</span>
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

      <Async q={q} lines={16}>
        {(d) => (
          <>
            <div className="nv-rule">
              <span className="icon">info</span>
              <span>
                {d.preset ? <><strong style={{ color: 'var(--text)' }}>{d.preset.name}.</strong> Recommended action: {d.preset.action}. </> : null}
                Ranked by {sort === 'priority' ? <code>{d.rule}</code> : SORTS.find((s) => s[0] === sort)?.[1].toLowerCase()} · <strong style={{ color: 'var(--text)' }}>{num(d.total)}</strong> customers
              </span>
            </div>
            {d.rows.length === 0 ? <Empty icon="search_off">No customer matches these filters. Untick "Only measured customers below 65" or clear a filter.</Empty> : (
              <div className="nv-tablebox">
                <div className="nv-scroll">
                  <table className="nv-table">
                    <thead><tr>
                      <th>Customer</th><th>Zone</th><th className="num">Global</th><th className="num">QoE</th><th className="num">QoS</th>
                      <th>Verdict</th><th>Next action</th><th className="num">Churn</th><th className="num">Priority</th>
                    </tr></thead>
                    <tbody>
                      {d.rows.map((r) => (
                        <tr key={r.customer_ref} className={`click${ref === r.customer_ref ? ' selected' : ''}`} onClick={() => nav({ ref: r.customer_ref })}>
                          <td className="text-nowrap"><strong>{r.customer_ref}</strong><div className="caption">{r.offer_name}</div></td>
                          <td>{r.ville}<div className="caption">{r.gouvernorat}</div></td>
                          <td className="num"><ScoreChip value={r.global} state={r.state} /></td>
                          <td className="num"><ScoreChip value={r.qoe} state={r.qoe == null ? 'not_evaluated' : undefined} /></td>
                          <td className="num"><ScoreChip value={r.qos} /></td>
                          <td><VerdictChip verdict={r.verdict} /></td>
                          <td>{r.action}<div className="caption">{r.owner}</div></td>
                          <td className="num">{prob(r.churn_p)}</td>
                          <td className="num"><strong style={{ color: 'var(--orange)' }}>{tnd(r.priority_tnd)}</strong></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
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
