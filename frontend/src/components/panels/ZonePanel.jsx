// Zone and site side panel (task F3): the eight items of the brief, with a source line.
import Link from 'next/link'
import { useEffect, useState } from 'react'
import { api, filterParams } from '../../lib/api'
import { bucketColour, BUCKETS } from '../../lib/colours'
import { fmtInt, fmtScore, fmtShare } from '../../lib/format'
import { useStore } from '../../state/store'
import { Badge, ErrorAlert, Loading } from '../common/States'
import ProofLink from '../trust/ProofLink'

const CAUSE_LABELS = { availability: 'Availability', saturation: 'Saturation', coverage: 'Coverage', none: 'None dominant' }

export function BucketChip({ bucket }) {
  const b = BUCKETS.find((x) => x.id === bucket) || BUCKETS[4]
  return <span className="nv-chip" style={{ background: bucketColour(bucket), color: bucket === 'ge35' ? '#fff' : '#000' }}>{b.label}</span>
}

function Figure({ label, value, proof }) {
  return (
    <div className="nv-figure">
      <div className="nv-figure-value">{proof ? <ProofLink {...proof}>{value}</ProofLink> : value}</div>
      <div className="nv-figure-label">{label}</div>
    </div>
  )
}

export default function ZonePanel({ level, id, onAction }) {
  const { state } = useStore()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const path = level === 'site' ? `/sites/${encodeURIComponent(id)}` : `/zones/${level}/${encodeURIComponent(id)}`

  useEffect(() => {
    const ctl = new AbortController()
    setData(null); setError(null)
    api.get(path, filterParams(state.filters), { signal: ctl.signal }).then(setData).catch((e) => e.name !== 'AbortError' && setError(e))
    return () => ctl.abort()
  }, [path, state.filters])

  if (error) return <ErrorAlert error={error} />
  if (!data) return <Loading lines={8} />
  const proofBase = { level, zoneId: id }
  const t = data.trend
  return (
    <div className="nv-panel">
      <header className="nv-panel-head">
        <h2 className="h5 mb-1">{data.zone_name}</h2>
        <BucketChip bucket={data.bucket} />
        <div className="nv-caption">{data.period?.note} {Object.keys(data.source?.filters || {}).length ? `· ${Object.entries(data.source.filters).map(([k, v]) => `${k} ${v}`).join(', ')}` : ''}</div>
      </header>

      <div className="nv-figures">
        <Figure label="Customers evaluated" value={fmtInt(data.customers_evaluated)} proof={{ ...proofBase, metric: 'customers_evaluated' }} />
        <Figure label="Customers below 65" value={fmtInt(data.customers_impacted)} proof={{ ...proofBase, metric: 'customers_impacted' }} />
        <Figure label="Share below 65" value={fmtShare(data.share_below_65)} proof={{ ...proofBase, metric: 'share_below_65' }} />
        <Figure label="Mean score" value={fmtScore(data.mean_score)} proof={{ ...proofBase, metric: 'mean_global' }} />
        <Figure label="Coverage" value={fmtShare(data.coverage)} />
        <Figure label="Expected churners" value={fmtInt(data.churn_expected)} proof={{ ...proofBase, metric: 'churn_expected' }} />
      </div>

      <section>
        <h3 className="nv-h3">Score parts</h3>
        <div className="nv-parts">
          <span>QoE {fmtScore(data.parts?.qoe)}</span><span>QoS {fmtScore(data.parts?.qos)}</span><span>Behaviour {fmtScore(data.parts?.behaviour)}</span>
        </div>
      </section>

      <section>
        <h3 className="nv-h3">Trend</h3>
        {t ? (
          <p className="mb-1">{t.metric}: {t.current}/100 against {t.previous}/100 in {t.previous_period} <strong className={t.delta < 0 ? 'text-danger' : 'text-success'}>({t.delta > 0 ? '+' : ''}{t.delta} pts)</strong></p>
        ) : <p className="nv-caption">No previous period for this zone.</p>}
      </section>

      <section>
        <h3 className="nv-h3">Why critical</h3>
        {data.why_critical?.length ? <ul className="nv-bullets">{data.why_critical.map((w, i) => <li key={i}>{w}</li>)}</ul> : <p className="nv-caption">Nothing stands out.</p>}
      </section>

      <section>
        <h3 className="nv-h3">Usages</h3>
        <table className="table table-sm nv-table">
          <thead><tr><th>Usage</th><th className="text-end">Measured</th><th className="text-end">Below 65</th><th className="text-end">Mean</th></tr></thead>
          <tbody>
            {data.usages.map((u) => (
              <tr key={u.usage}><td>{u.usage}{['video', 'access'].includes(u.usage) ? <Badge>proxy</Badge> : null}</td>
                <td className="text-end">{fmtInt(u.measured)}</td><td className="text-end">{fmtInt(u.below_65)}</td><td className="text-end">{fmtScore(u.mean_score)}</td></tr>
            ))}
          </tbody>
        </table>
      </section>

      <section>
        <h3 className="nv-h3">Network ({data.network?.period})</h3>
        <p className="mb-1">Probable cause: <strong>{CAUSE_LABELS[data.probable_cause] || data.probable_cause || '—'}</strong></p>
        <p className="mb-1">Degraded KPI families: {data.degraded_kpis?.length ? data.degraded_kpis.map((d) => `${d.family} ${d.note}/100`).join(', ') : 'none below 80'}</p>
        <p className="mb-1">Recurrence: {data.recurrence?.label || '—'}</p>
        {data.network?.incident_minutes_30d ? <p className="mb-1">Incident minutes: {fmtInt(data.network.incident_minutes_30d)}</p> : null}
      </section>

      {data.verdicts?.length ? (
        <section>
          <h3 className="nv-h3">Probable causes for customers below 65</h3>
          <ul className="nv-bullets">{data.verdicts.map((v) => <li key={v.verdict}>{v.verdict}: {fmtInt(v.n)}</li>)}</ul>
        </section>
      ) : null}

      {data.worst_sites?.length ? (
        <section>
          <h3 className="nv-h3">Worst sites</h3>
          <table className="table table-sm nv-table">
            <tbody>{data.worst_sites.map((s) => (
              <tr key={s.zone_id}><td>{s.zone_name}</td><td className="text-end">{fmtShare(s.share_below_65)}</td><td className="text-end">{fmtInt(s.below_65)}</td></tr>
            ))}</tbody>
          </table>
        </section>
      ) : null}

      <div className="nv-panel-actions">
        <Link className="btn btn-sm btn-outline-secondary" href={{ pathname: '/customers', query: level === 'site' ? { site: id } : level === 'delegation' ? { deleg: id } : level === 'governorate' ? { gov: id } : {} }}>See customers</Link>
        <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => onAction?.('export', data)}>Export</button>
        <button type="button" className="btn btn-sm btn-primary" onClick={() => onAction?.('action', data)}>Create action</button>
      </div>
      <footer className="nv-source">Source: {data.source?.tables?.join(', ')} · {data.period?.value}</footer>
    </div>
  )
}
