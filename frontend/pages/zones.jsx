import { useRouter } from 'next/router';
import Layout from '@/components/layout/Layout';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { num, pct, tnd, trend } from '@/lib/format';
import { Async, Empty } from '@/components/ui/States';
import { BucketChip, ScoreChip } from '@/components/ui/Chips';
import SortTable from '@/components/lists/SortTable';
import ZonePanel from '@/components/panels/ZonePanel';
import { useToast } from '@/components/ui/Toast';

const LEVELS = [['governorate', 'Governorates'], ['delegation', 'Delegations'], ['site', 'Sites']];

export default function Zones() {
  const router = useRouter();
  const { filters, setFilter, meta } = useFilters();
  const level = router.query.level || 'governorate';
  const selected = router.query.id || null;
  const panelLevel = router.query.plevel || level;
  const q = useApi(router.isReady ? '/zones' : null, { level, ...filters });
  const [toast, setToast] = useToast();

  const nav = (patch) => router.replace({ pathname: '/zones', query: { ...router.query, ...patch } }, undefined, { shallow: true });
  const open = (id, l = level) => nav({ id, plevel: l });
  const close = () => { const { id, plevel, ...rest } = router.query; router.replace({ pathname: '/zones', query: rest }, undefined, { shallow: true }); };
  const govName = meta?.governorates?.find((g) => g.id === filters.gov)?.name;

  const columns = [
    { key: 'name', label: level === 'site' ? 'Site' : level === 'delegation' ? 'Delegation' : 'Governorate', render: (r) => <strong>{r.name}</strong> },
    ...(level !== 'governorate' ? [{ key: 'gouvernorat', label: 'Governorate' }] : []),
    { key: 'share_below_65', label: 'Below 65', num: true, render: (r) => <BucketChip bucket={r.bucket} share={r.share_below_65} /> },
    { key: 'below_65', label: 'Impacted', num: true, render: (r) => num(r.below_65) },
    { key: 'measured', label: 'Evaluated', num: true, render: (r) => num(r.measured) },
    { key: 'mean_score', label: 'Score', num: true, render: (r) => <ScoreChip value={r.mean_score} /> },
    { key: 'trend', label: 'Trend', num: true, render: (r) => <span className="mono">{trend(r.trend)}</span> },
    { key: 'mean_qoe', label: 'QoE', num: true, render: (r) => <ScoreChip value={r.mean_qoe} /> },
    { key: 'mean_qos', label: 'QoS', num: true, render: (r) => <ScoreChip value={r.mean_qos} /> },
    { key: 'coverage', label: 'Coverage', num: true, render: (r) => pct(r.coverage, 0) },
    { key: 'priority_tnd', label: 'Value at risk', num: true, render: (r) => tnd(r.priority_tnd) },
    ...(level === 'governorate' ? [{ key: 'drill', label: '', nosort: true, render: (r) => (
      <button type="button" className="btn btn-link btn-sm p-0" onClick={(e) => { e.stopPropagation(); setFilter('gov', r.id); nav({ level: 'delegation', id: undefined, plevel: undefined }); }}>Delegations ›</button>
    ) }] : []),
  ];

  return (
    <Layout title="Zones" side={selected && <ZonePanel key={`${panelLevel}-${selected}`} level={panelLevel} id={selected} onClose={close} onSite={(s) => open(s, 'site')} onToast={setToast} />}>
      <div className="nv-crumb px-0 pt-0">
        <button type="button" onClick={() => { setFilter('gov', ''); nav({ level: 'governorate', id: undefined, plevel: undefined }); }}>National</button>
        {govName && <> › <button type="button" onClick={() => nav({ level: 'delegation', id: undefined, plevel: undefined })}>{govName}</button></>}
        {selected && <> › <strong>{selected}</strong></>}
      </div>
      <div className="nv-head">
        <div>
          <h1>Where are customers unhappy?</h1>
          <div className="caption">Share of measured customers below 65, by zone. Click a row for the zone panel. The map comes next.</div>
        </div>
        <div className="btn-group" role="group" aria-label="Level">
          {LEVELS.map(([l, label]) => (
            <button key={l} type="button" className={`btn btn-sm ${level === l ? 'btn-dark' : 'btn-outline-secondary'}`} onClick={() => nav({ level: l, id: undefined, plevel: undefined })}>{label}</button>
          ))}
        </div>
      </div>
      <Async q={q} lines={14}>
        {(d) => d.rows.length === 0
          ? <Empty>No zone matches these filters. Clear a filter to see more.</Empty>
          : <SortTable columns={columns} rows={d.rows} rowKey={(r) => String(r.id)} selected={selected} onRow={(r) => open(String(r.id))} />}
      </Async>
      <div className="caption mt-2">Buckets: &lt; 10 % green · 10–20 % yellow · 20–35 % orange · ≥ 35 % red · grey = not evaluated.</div>
      {toast}
    </Layout>
  );
}
