import { useState } from 'react';
import { useRouter } from 'next/router';
import { useApi } from '@/lib/useApi';
import { num, pct, score, trend } from '@/lib/format';
import { useFilters } from '@/state/filters';
import { Async, Empty } from '@/components/ui/States';
import { PanelSkeleton } from '@/components/ui/Skeleton';
import { BucketChip, ScoreChip } from '@/components/ui/Chips';
import { Ring } from '@/components/ui/Tile';
import VerdictBar from '@/components/charts/VerdictBar';
import ActionDialog from '@/components/ui/ActionDialog';
import ExportDialog from '@/components/ui/ExportDialog';
import Proof from '@/components/ui/Proof';

const LEVEL_FILTER = { region: 'region', district: 'district', governorate: 'gov', delegation: 'deleg', imada: 'imada', site: 'site' };
const LEVEL_LABEL = { region: 'economic region', district: 'district (2023)', imada: 'imada' };

const CMP = [
  ['Below 65', (z) => z.share_below_65, (v) => pct(v), 'down'],
  ['Mean score', (z) => z.mean_score, (v) => (v == null ? 'n.e.' : v.toFixed(1)), 'up'],
  ['Impacted', (z) => z.below_65, num, 'down'],
  ['QoE', (z) => z.mean_qoe, (v) => (v == null ? 'n.e.' : v.toFixed(1)), 'up'],
  ['QoS', (z) => z.mean_qos, (v) => (v == null ? 'n.e.' : v.toFixed(1)), 'up'],
  ['Network verdict', (z) => z.verdicts?.find((r) => r.verdict === 'network')?.share ?? 0, (v) => pct(v, 0), null],
];

/** Pinned zone against the open one, figure by figure. */
function Compare({ pinned, z, onUnpin }) {
  const { filters } = useFilters();
  const q = useApi(`/zones/${pinned.level}/${encodeURIComponent(pinned.id)}`, filters);
  return (
    <div className="nv-compare">
      <div className="d-flex align-items-center mb-2">
        <h3 className="mb-0">Compare</h3>
        <button type="button" className="btn btn-sm btn-outline-secondary ms-auto" onClick={onUnpin}><span className="icon">close</span>Unpin</button>
      </div>
      {q.data && (
        <table className="nv-table">
          <thead><tr><th /><th className="num"><span className="icon" style={{ fontSize: 14, verticalAlign: -2 }}>push_pin</span> {q.data.name}</th><th className="num">{z.name}</th></tr></thead>
          <tbody>{CMP.map(([label, get, fmt, better]) => {
            const a = get(q.data); const b = get(z);
            const worse = better && a != null && b != null && a !== b && ((better === 'down') ? b > a : b < a);
            return <tr key={label}><td className="caption">{label}</td><td className="num">{fmt(a)}</td><td className="num" style={{ color: better && a != null && b != null && a !== b ? (worse ? 'var(--bad)' : 'var(--good)') : undefined, fontWeight: 600 }}>{fmt(b)}</td></tr>;
          })}</tbody>
        </table>
      )}
    </div>
  );
}

export default function ZonePanel({ level, id, name, onClose, onSite, onToast, pinned, onPin }) {
  const router = useRouter();
  const { filters } = useFilters();
  const q = useApi(`/zones/${level}/${encodeURIComponent(id)}`, filters);
  const [dialog, setDialog] = useState(null);
  const scoped = { ...filters, [LEVEL_FILTER[level]]: id };
  const scope = { [LEVEL_FILTER[level]]: id };
  const { reset, active } = useFilters();

  // The map draws every Map Tunisia division; customers sit only in some. An empty zone is a fact, not an error.
  if (q.error?.status === 404) {
    const kind = (LEVEL_LABEL[level] || level).toLowerCase();
    return (
      <>
        <div className="nv-phead">
          <div><div className="kind">{LEVEL_LABEL[level] || level}</div><h2>{name || id}</h2>{name && name !== id && <div className="caption mono">{id}</div>}</div>
          <button type="button" className="btn-close" aria-label="Close panel" onClick={onClose} />
        </div>
        {active > 0 ? (
          <Empty title={`No customer in this ${kind} for these filters`} icons={['zones', 'filter_alt_off', 'customers']}
            action={<button type="button" className="nv-act primary" onClick={reset}><span className="icon">restart_alt</span>Clear the filters</button>}>
            Customers live here, but none matches the {active} filter{active > 1 ? 's' : ''} in the bar above.
          </Empty>
        ) : (
          <Empty title={`No customer lives in this ${kind}`} icons={['zones', 'location_off', 'customers']}
            action={<button type="button" className="nv-act" onClick={onClose}><span className="icon">close</span>Close</button>}>
            The map draws every division of Tunisia; customers are placed by their home site, and none of them has one here.
          </Empty>
        )}
      </>
    );
  }

  return (
    <Async q={q} skeleton={<PanelSkeleton tiles={4} kind="zone" />}>
      {(z) => (
        <>
          <div className="nv-phead">
            <div>
              <div className="kind">{LEVEL_LABEL[level] || level}</div>
              <h2>{z.name}</h2>
              <div className="caption">{z.site ? `${z.site.ville}, ${z.site.gouvernorat}` : `${num(z.customers)} customers`}</div>
            </div>
            <button type="button" className="btn-close" aria-label="Close panel" onClick={onClose} />
          </div>

          <div className="d-flex align-items-center gap-3">
            <Proof metric="mean_score" scope={scope} block><Ring value={z.mean_score} /></Proof>
            <div>
              <div className="mb-1"><Proof metric="share_below_65" scope={scope}><BucketChip bucket={z.bucket} share={z.share_below_65} /></Proof></div>
              <div style={{ color: 'var(--text-2)' }}>of measured customers below 65</div>
              {z.trend != null && <div className="mono" style={{ color: z.trend < 0 ? 'var(--bad)' : 'var(--good)', fontWeight: 600 }}>{trend(z.trend)} vs previous</div>}
            </div>
          </div>

          {pinned && pinned.id !== id && <Compare pinned={pinned} z={z} onUnpin={() => onPin(null)} />}

          <div className="nv-figs">
            <div><div className="caption">Evaluated</div><div className="fig"><Proof metric="measured" scope={scope}>{num(z.measured)}</Proof></div></div>
            <div><div className="caption">Impacted</div><div className="fig"><Proof metric="below_65" scope={scope}>{num(z.below_65)}</Proof></div></div>
            <div><div className="caption">Coverage</div><div className="fig"><Proof metric="coverage" scope={scope}>{pct(z.coverage, 0)}</Proof></div></div>
            <div><div className="caption">Churners</div><div className="fig"><Proof metric="churn_expected" scope={scope}>{num(z.churn_expected)}</Proof></div></div>
          </div>

          {z.served && (
            <div className="nv-box flat">
              <h3>Read from nearby sites</h3>
              <p className="mb-0">
                No measured customer lives on a site inside this imada{z.own_customers ? ` (${num(z.own_customers)} customers, none measured by session data)` : ''}.
                These figures are the measured customers of the {z.served.sites.length === 1 ? 'nearest site' : `${z.served.sites.length} nearest sites`} that
                cover it: {z.served.sites.map((s) => `${s.site_code} (${s.km === 0 ? 'inside' : `${s.km} km`})`).join(', ')}.
              </p>
            </div>
          )}

          {z.why?.length > 0 && (
            <div className="nv-box flat">
              <h3>Why it is flagged</h3>
              <ul className="ps-3 nv-why">{z.why.map((w) => <li key={w}>{w}</li>)}</ul>
            </div>
          )}

          <div className="mb-3">
            <h3>Probable verdict of impacted customers</h3>
            <VerdictBar rows={z.verdicts} />
          </div>

          <div className="mb-3">
            <h3>Scores</h3>
            <div className="d-flex gap-3 flex-wrap">
              <span>QoE <Proof metric="qoe" scope={scope}><ScoreChip value={z.mean_qoe} /></Proof></span>
              <span>QoS <Proof metric="qos" scope={scope}><ScoreChip value={z.mean_qos} /></Proof></span>
              <span>Behaviour <Proof metric="behaviour" scope={scope}><ScoreChip value={z.mean_behaviour} /></Proof></span>
            </div>
          </div>

          {z.devices?.length > 0 && (
            <div className="mb-3">
              <h3>Devices of impacted customers</h3>
              {z.devices.map((d) => <div key={d.device_model} className="nv-kv"><span>{d.device_model}</span><strong>{d.n}</strong></div>)}
            </div>
          )}

          {level !== 'site' && z.worst_sites?.length > 0 && (
            <div className="mb-3">
              <h3>Worst sites</h3>
              <table className="nv-table">
                <thead><tr><th>Site</th><th>Delegation</th><th className="num">Below 65</th><th className="num">Score</th></tr></thead>
                <tbody>
                  {z.worst_sites.map((s) => (
                    <tr key={s.site_code} className="click" onClick={() => onSite?.(s.site_code)}>
                      <td><strong>{s.site_code}</strong></td><td>{s.ville}</td>
                      <td className="num">{num(s.below_65)}/{num(s.measured)}</td>
                      <td className="num"><ScoreChip value={s.mean_score} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="nv-actions">
            {level === 'site' && <button type="button" className="btn btn-primary" onClick={() => router.push({ pathname: '/priorities', query: { site: id, tab: 'twin' } })}><span className="icon">science</span>Simulate fixes</button>}
            <button type="button" className={`btn ${level === 'site' ? 'btn-outline-secondary' : 'btn-primary'}`} onClick={() => setDialog('action')}><span className="icon">add_task</span>Create action</button>
            <button type="button" className="btn btn-outline-secondary" onClick={() => router.push({ pathname: '/customers', query: { [LEVEL_FILTER[level]]: id, label: z.name } })}><span className="icon">groups</span>Customers</button>
            <button type="button" className="btn btn-outline-secondary" onClick={() => setDialog('export')}><span className="icon">download</span>Export</button>
            {onPin && <button type="button" className={`btn btn-outline-secondary${pinned?.id === id ? ' on' : ''}`} onClick={() => onPin(pinned?.id === id ? null : { level, id, name: z.name })} title="Pin this zone, then open another to compare"><span className="icon">push_pin</span>{pinned?.id === id ? 'Pinned' : 'Pin to compare'}</button>}
          </div>
          <div className="caption">Source: {z.source}. Mean score {score(z.mean_score)}, previous {score(z.mean_prev)}.</div>

          {dialog === 'action' && (
            <ActionDialog kind={level === 'site' ? 'site' : 'zone'} target={id} title={`Investigate ${z.name}: ${z.below_65} customers below 65`}
              owner={z.verdicts?.[0]?.verdict === 'network' ? 'Radio team' : 'Commercial'}
              detail={{ zone: z.name, impacted: z.below_65, share_below_65: `${z.share_below_65} %` }}
              onClose={() => setDialog(null)} onDone={(r) => onToast?.(`Action #${r.id} created, to validate`)} />
          )}
          {dialog === 'export' && (
            <ExportDialog name={`customers_${level}_${id}`} filters={{ ...scoped, score_max: 65 }} sort="priority"
              onClose={() => setDialog(null)} onDone={(n) => onToast?.(`${n} customers exported`)} />
          )}
        </>
      )}
    </Async>
  );
}
