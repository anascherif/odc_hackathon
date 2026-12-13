import dynamic from 'next/dynamic';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/router';
import Layout from '@/components/layout/Layout';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { BUCKETS, num, pct, tnd, trend } from '@/lib/format';
import { Async, Empty, Loading } from '@/components/ui/States';
import { BucketChip, ScoreChip } from '@/components/ui/Chips';
import SortTable from '@/components/lists/SortTable';
import ZonePanel from '@/components/panels/ZonePanel';
import { useToast } from '@/components/ui/Toast';
import SavedViews from '@/components/layout/SavedViews';

const TunisiaMap = dynamic(() => import('@/components/map/TunisiaMap'), { ssr: false, loading: () => <div className="nv-map"><div className="p-4"><Loading lines={4} /></div></div> });

// the boundaries never change: load them once per tab and keep them across pages
const geoMemo = { geo: null, p: null };
function useGeo() {
  const [geo, setGeo] = useState(geoMemo.geo || { gov: null, del: null });
  useEffect(() => {
    if (geoMemo.geo) return undefined;
    geoMemo.p = geoMemo.p || Promise.all(['/geo/tunisia_governorates.geojson', '/geo/tunisia_delegations.geojson'].map((u) => fetch(u).then((r) => r.json())))
      .then(([gov, del]) => { geoMemo.geo = { gov, del }; return geoMemo.geo; })
      .catch(() => { geoMemo.p = null; return { gov: { features: [] }, del: { features: [] } }; });
    let live = true;
    geoMemo.p.then((g) => live && setGeo(g));
    return () => { live = false; };
  }, []);
  return geo;
}

export default function Zones() {
  const router = useRouter();
  const { filters, meta } = useFilters();
  const { g = '', d = '', s = '', view = 'map', metric = 'share' } = router.query;
  const ready = router.isReady;
  const geo = useGeo();
  const [toast, setToast] = useToast();
  const [pinned, setPinned] = useState(null);
  // ?pin=ID (from the assistant's "compare"): pin that zone, then the open one is compared with it
  useEffect(() => {
    const p = router.query.pin;
    if (!p) return;
    setPinned({ level: String(p).length > 4 ? 'delegation' : 'governorate', id: String(p), name: String(p) });
    nav({ pin: '' });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [router.query.pin]);

  const base = { ...filters };
  const govs = useApi(ready ? '/zones' : null, { ...base, level: 'governorate' });
  const dels = useApi(ready && g ? '/zones' : null, { ...base, level: 'delegation', gov: g });
  const sites = useApi(ready && g ? '/zones' : null, { ...base, level: 'site', gov: g, deleg: d || undefined });
  const mapSites = useApi(ready && view === 'map' ? '/zones' : null, { ...base, level: 'site' });

  const nav = (patch) => router.replace({ pathname: '/zones', query: Object.fromEntries(Object.entries({ ...router.query, ...patch }).filter(([, v]) => v)) }, undefined, { shallow: true });
  const pickGov = (id) => nav({ g: id, d: '', s: '' });
  const pickDeleg = (id, gov) => nav({ g: gov || g, d: id, s: '' });
  const pickSite = (id) => nav({ s: id });

  const govName = govs.data?.rows.find((r) => r.id === g)?.name || meta?.governorates?.find((x) => x.id === g)?.name || g;
  const delName = dels.data?.rows.find((r) => r.id === d)?.name || d;

  // the side panel follows the deepest selection
  const panel = s ? ['site', s] : d ? ['delegation', d] : g ? ['governorate', g] : null;
  // the table lists the children of the current scope
  const level = d ? 'site' : g ? 'delegation' : 'governorate';
  const tableQ = level === 'governorate' ? govs : level === 'delegation' ? dels : sites;
  const onRow = (r) => (level === 'governorate' ? pickGov(r.id) : level === 'delegation' ? pickDeleg(r.id) : pickSite(r.id));

  const columns = [
    { key: 'name', label: level === 'site' ? 'Site' : level === 'delegation' ? 'Delegation' : 'Governorate', render: (r) => <strong>{level === 'site' ? r.id : r.name}</strong> },
    { key: 'share_below_65', label: 'Below 65', num: true, render: (r) => <BucketChip bucket={r.bucket} share={r.share_below_65} /> },
    { key: 'below_65', label: 'Impacted', num: true, render: (r) => num(r.below_65) },
    { key: 'measured', label: 'Evaluated', num: true, render: (r) => num(r.measured) },
    { key: 'mean_score', label: 'Score', num: true, render: (r) => <ScoreChip value={r.mean_score} /> },
    { key: 'trend', label: 'Trend', num: true, render: (r) => <span className="mono" style={{ color: r.trend < 0 ? 'var(--bad)' : 'var(--good)' }}>{trend(r.trend)}</span> },
    { key: 'mean_qoe', label: 'QoE', num: true, render: (r) => <ScoreChip value={r.mean_qoe} /> },
    { key: 'mean_qos', label: 'QoS', num: true, render: (r) => <ScoreChip value={r.mean_qos} /> },
    { key: 'coverage', label: 'Coverage', num: true, render: (r) => pct(r.coverage, 0) },
    { key: 'churn_rate', label: 'Churn', num: true, render: (r) => (r.churn_rate == null ? '—' : `${r.churn_rate.toFixed(1)} %`) },
    { key: 'complaints_per_1000', label: 'Contacts / 1,000', num: true, render: (r) => num(r.complaints_per_1000) },
    { key: 'priority_tnd', label: 'Value at risk', num: true, render: (r) => tnd(r.priority_tnd) },
  ];

  return (
    <Layout title="Zones" side={panel && <ZonePanel key={panel.join('-')} level={panel[0]} id={panel[1]} onClose={() => nav(s ? { s: '' } : d ? { d: '' } : { g: '' })} onSite={pickSite} onToast={setToast} pinned={pinned} onPin={(p) => { setPinned(p); if (p) setToast(`${p.name} pinned: open another zone to compare`); }} />}>
      <div className="d-flex align-items-center gap-3 mb-3">
        <div className="nv-crumb mb-0">
          <button type="button" onClick={() => nav({ g: '', d: '', s: '' })}><span className="icon" style={{ fontSize: 16 }}>public</span> Tunisia</button>
          {g && <> › <button type="button" onClick={() => nav({ d: '', s: '' })}>{govName}</button></>}
          {d && <> › <button type="button" onClick={() => nav({ s: '' })}>{delName}</button></>}
          {s && <> › <strong>{s}</strong></>}
        </div>
        <div className="ms-auto">
          <SavedViews query={router.query} onToast={setToast}
            onRestore={(q) => router.replace({ pathname: '/zones', query: q }, undefined, { shallow: true })} />
        </div>
        <div className="nv-seg" role="group" aria-label="View">
          <button type="button" className={view === 'map' ? 'on' : ''} onClick={() => nav({ view: 'map' })}><span className="icon" style={{ fontSize: 16 }}>map</span> Map</button>
          <button type="button" className={view === 'table' ? 'on' : ''} onClick={() => nav({ view: 'table' })}><span className="icon" style={{ fontSize: 16 }}>table_rows</span> Table</button>
        </div>
      </div>

      {view === 'map' ? (
        <TunisiaMap govGeo={geo.gov} delGeo={geo.del} govRows={govs.data?.rows} delRows={dels.data?.rows} siteRows={mapSites.data?.rows}
          scope={{ gov: g, deleg: d, site: s }} metric={metric} onMetric={(m) => nav({ metric: m })}
          onGov={pickGov} onDeleg={pickDeleg} onSite={pickSite} onClearSite={() => nav({ s: '' })} />
      ) : (
        <Async q={tableQ} lines={14}>
          {(data) => (data.rows.length === 0
            ? <Empty>No zone matches these filters. Clear a filter to see more.</Empty>
            : <div className="nv-tablebox"><SortTable columns={columns.filter((c) => c.key !== 'trend' || data.rows.some((r) => r.trend != null))} rows={data.rows} rowKey={(r) => String(r.id)} selected={level === 'site' ? s : level === 'delegation' ? d : g} onRow={onRow} /></div>)}
        </Async>
      )}
      {view === 'table' && <div className="nv-legend">{Object.values(BUCKETS).map((b) => <span key={b.label}><span className="nv-dot" style={{ background: b.c }} />{b.label}</span>)}</div>}
      {toast}
    </Layout>
  );
}
