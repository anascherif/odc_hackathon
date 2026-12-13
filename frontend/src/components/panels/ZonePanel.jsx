import { useState } from 'react';
import { useRouter } from 'next/router';
import { useApi } from '@/lib/useApi';
import { num, pct, score, trend } from '@/lib/format';
import { useFilters } from '@/state/filters';
import { Async } from '@/components/ui/States';
import { BucketChip, ScoreChip } from '@/components/ui/Chips';
import VerdictBar from '@/components/charts/VerdictBar';
import ActionDialog from '@/components/ui/ActionDialog';
import ExportDialog from '@/components/ui/ExportDialog';

const LEVEL_FILTER = { governorate: 'gov', delegation: 'deleg', site: 'site' };

export default function ZonePanel({ level, id, onClose, onSite, onToast }) {
  const router = useRouter();
  const { filters } = useFilters();
  const q = useApi(`/zones/${level}/${encodeURIComponent(id)}`, filters);
  const [dialog, setDialog] = useState(null);
  const scoped = { ...filters, [LEVEL_FILTER[level]]: id };

  return (
    <Async q={q} lines={12}>
      {(z) => (
        <>
          <div className="d-flex justify-content-between align-items-start">
            <div>
              <div className="caption text-uppercase">{level}</div>
              <h2 className="mb-1">{z.name}{z.site ? ` · ${z.site.ville}` : ''}</h2>
            </div>
            <button type="button" className="btn-close" aria-label="Close panel" onClick={onClose} />
          </div>
          <div className="d-flex align-items-center gap-2"><BucketChip bucket={z.bucket} share={z.share_below_65} /><span className="caption">of measured customers below 65</span></div>

          <div className="nv-figs">
            <div><div className="caption">Evaluated</div><div className="fig">{num(z.measured)}</div><div className="caption">of {num(z.customers)}</div></div>
            <div><div className="caption">Impacted</div><div className="fig">{num(z.below_65)}</div><div className="caption">below 65</div></div>
            <div><div className="caption">Mean score</div><div className="fig"><ScoreChip value={z.mean_score} /></div><div className="caption mono">{trend(z.trend)} vs prev.</div></div>
            <div><div className="caption">Coverage</div><div className="fig">{pct(z.coverage, 0)}</div><div className="caption">QoE measured</div></div>
          </div>

          {z.why?.length > 0 && (
            <div className="mb-3">
              <h3>Why it is flagged</h3>
              <ul className="ps-3 mb-0">{z.why.map((w) => <li key={w}>{w}</li>)}</ul>
            </div>
          )}

          <div className="mb-3">
            <h3>Probable verdict of impacted customers</h3>
            <VerdictBar rows={z.verdicts} />
          </div>

          <div className="mb-3">
            <h3>Usage scores</h3>
            <div className="d-flex gap-3">
              <span>QoE <ScoreChip value={z.mean_qoe} /></span>
              <span>QoS <ScoreChip value={z.mean_qos} /></span>
              <span>Behaviour <ScoreChip value={z.mean_behaviour} /></span>
            </div>
          </div>

          {z.devices?.length > 0 && (
            <div className="mb-3">
              <h3>Devices of impacted customers</h3>
              <ul className="ps-3 mb-0">{z.devices.map((d) => <li key={d.device_model}>{d.device_model}: {d.n}</li>)}</ul>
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
                      <td>{s.site_code}</td><td>{s.ville}</td>
                      <td className="num">{num(s.below_65)}/{num(s.measured)}</td>
                      <td className="num"><ScoreChip value={s.mean_score} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="d-flex gap-2 flex-wrap mb-3">
            <button type="button" className="btn btn-outline-secondary btn-sm" onClick={() => router.push({ pathname: '/customers', query: { [LEVEL_FILTER[level]]: id, label: z.name } })}>See customers</button>
            <button type="button" className="btn btn-outline-secondary btn-sm" onClick={() => setDialog('export')}>Export</button>
            <button type="button" className="btn btn-primary btn-sm" onClick={() => setDialog('action')}>Create action</button>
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
