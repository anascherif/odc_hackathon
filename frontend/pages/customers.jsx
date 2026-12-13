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

const SORTS = [['priority', 'Priority (TND)'], ['score', 'Lowest score'], ['churn', 'Churn probability'], ['value', 'Monthly value']];
const PAGE = 50;
const SCOPE_KEYS = ['gov', 'deleg', 'site', 'q'];

export default function Customers() {
  const router = useRouter();
  const { filters, meta } = useFilters();
  const { ref, preset = '', sort = 'priority', page = '0', below = '1', label } = router.query;
  const scope = Object.fromEntries(SCOPE_KEYS.filter((k) => router.query[k]).map((k) => [k, router.query[k]]));
  const params = { ...filters, ...scope, preset, sort, score_max: below === '1' ? 65 : undefined, limit: PAGE, offset: Number(page) * PAGE };
  const q = useApi(router.isReady ? '/customers' : null, params);
  const [exporting, setExporting] = useState(false);
  const [toast, setToast] = useToast();

  const nav = (patch) => router.replace({ pathname: '/customers', query: Object.fromEntries(Object.entries({ ...router.query, ...patch }).filter(([, v]) => v !== undefined && v !== '')) }, undefined, { shallow: true });
  const presets = meta?.presets || [];
  const { limit, offset, ...exportFilters } = params;

  return (
    <Layout title="Customers" side={ref && <CustomerCard key={ref} customerRef={ref} onClose={() => nav({ ref: undefined })} onToast={setToast} />}>
      <div className="nv-head">
        <div>
          <h1>Which customers do we act on first?</h1>
          <div className="caption">Target lists ranked by priority. Click a customer for the scorecard.</div>
        </div>
        <button type="button" className="btn btn-primary" onClick={() => setExporting(true)} disabled={!q.data?.total}>Export list</button>
      </div>

      <div className="d-flex flex-wrap gap-2 mb-3" role="group" aria-label="Target lists">
        <button type="button" className={`btn btn-sm ${!preset ? 'btn-dark' : 'btn-outline-secondary'}`} onClick={() => nav({ preset: undefined, page: undefined })}>All customers</button>
        {presets.map((p) => (
          <button key={p.id} type="button" title={p.action} className={`btn btn-sm ${preset === p.id ? 'btn-dark' : 'btn-outline-secondary'}`} onClick={() => nav({ preset: p.id, page: undefined })}>{p.name}</button>
        ))}
      </div>

      <div className="d-flex align-items-center gap-3 mb-2 flex-wrap">
        {Object.keys(scope).length > 0 && (
          <span className="nv-pill">{label || Object.values(scope).join(' · ')}<button type="button" aria-label="Remove zone" onClick={() => nav({ gov: undefined, deleg: undefined, site: undefined, q: undefined, label: undefined, page: undefined })}>×</button></span>
        )}
        <div className="form-check mb-0">
          <input className="form-check-input" type="checkbox" id="below" checked={below === '1'} onChange={(e) => nav({ below: e.target.checked ? '1' : '0', page: undefined })} />
          <label className="form-check-label" htmlFor="below">Only scores below 65</label>
        </div>
        <div className="d-flex align-items-center gap-2">
          <label htmlFor="sort" className="fw-bold">Rank by</label>
          <select id="sort" className="form-select form-select-sm w-auto" value={sort} onChange={(e) => nav({ sort: e.target.value, page: undefined })}>
            {SORTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </div>
      </div>

      <Async q={q} lines={16}>
        {(d) => (
          <>
            <div className="nv-rule">
              {d.preset ? <><strong>{d.preset.name}.</strong> Recommended action: {d.preset.action}. </> : null}
              Ranking: {sort === 'priority' ? d.rule : SORTS.find((s) => s[0] === sort)?.[1]}. <strong>{num(d.total)}</strong> customers.
            </div>
            {d.rows.length === 0 ? <Empty>No customer matches these filters. Untick "Only scores below 65" or clear a filter.</Empty> : (
              <div className="nv-scroll">
                <table className="nv-table">
                  <thead><tr>
                    <th>Customer</th><th>Product</th><th>Zone</th><th className="num">Global</th><th className="num">QoE</th><th className="num">QoS</th>
                    <th>Verdict</th><th>Next action</th><th className="num">Churn</th><th className="num">Priority</th>
                  </tr></thead>
                  <tbody>
                    {d.rows.map((r) => (
                      <tr key={r.customer_ref} className={`click${ref === r.customer_ref ? ' selected' : ''}`} onClick={() => nav({ ref: r.customer_ref })}>
                        <td><strong>{r.customer_ref}</strong></td>
                        <td>{r.product === 'maxbox' ? 'Maxbox' : 'Mobile'}<div className="caption">{r.offer_name}</div></td>
                        <td>{r.ville}<div className="caption">{r.gouvernorat} · {r.home_site}</div></td>
                        <td className="num"><ScoreChip value={r.global} state={r.state} /></td>
                        <td className="num"><ScoreChip value={r.qoe} state={r.qoe == null ? 'not_evaluated' : undefined} /></td>
                        <td className="num"><ScoreChip value={r.qos} /></td>
                        <td><VerdictChip verdict={r.verdict} /></td>
                        <td>{r.action}<div className="caption">{r.owner}</div></td>
                        <td className="num">{prob(r.churn_p)}</td>
                        <td className="num"><strong>{tnd(r.priority_tnd)}</strong></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {d.total > PAGE && (
              <div className="d-flex align-items-center gap-2 mt-2">
                <button type="button" className="btn btn-sm btn-outline-secondary" disabled={Number(page) === 0} onClick={() => nav({ page: String(Number(page) - 1) })}>Previous</button>
                <span>{Number(page) * PAGE + 1}–{Math.min(d.total, (Number(page) + 1) * PAGE)} of {num(d.total)}</span>
                <button type="button" className="btn btn-sm btn-outline-secondary" disabled={(Number(page) + 1) * PAGE >= d.total} onClick={() => nav({ page: String(Number(page) + 1) })}>Next</button>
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
