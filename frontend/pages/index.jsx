// Executive view (task F6): tiles, brief grid, per-product matrix, timeline, verdicts, action plan.
import Link from 'next/link'
import { useEffect, useState } from 'react'
import { ErrorAlert, Loading } from '../src/components/common/States'
import AppLayout from '../src/components/layout/AppLayout'
import Timeline from '../src/components/charts/Timeline'
import ProofLink from '../src/components/trust/ProofLink'
import { api, filterParams } from '../src/lib/api'
import { GRID, VERDICTS, gridLevel } from '../src/lib/colours'
import { fmtInt, fmtScore, fmtShare, fmtTnd } from '../src/lib/format'
import { useStore } from '../src/state/store'

function Tile({ label, value, sub, proof }) {
  return (
    <div className="nv-tile">
      <div className="nv-tile-label">{label}</div>
      <div className="nv-tile-value">{proof ? <ProofLink metric={proof}>{value}</ProofLink> : value}</div>
      {sub ? <div className="nv-caption">{sub}</div> : null}
    </div>
  )
}

export default function Executive() {
  const { state } = useStore()
  const [d, setD] = useState(null)
  const [plan, setPlan] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    const ctl = new AbortController()
    setD(null); setError(null)
    api.get('/dashboard', filterParams(state.filters), { signal: ctl.signal }).then(setD).catch((e) => e.name !== 'AbortError' && setError(e))
    api.get('/priorities/sites', { ...filterParams(state.filters), limit: 5 }, { signal: ctl.signal }).then(setPlan).catch(() => {})
    return () => ctl.abort()
  }, [state.filters])

  return (
    <AppLayout title="Executive view" breadcrumb={false}>
      <h1 className="nv-page-title">Customer experience, November 2026</h1>
      {error ? <ErrorAlert error={error} /> : !d ? <Loading lines={8} /> : (
        <>
          <p className="nv-caption">{d.period.note}</p>
          <div className="nv-tiles">
            <Tile label="Mean global score" value={fmtScore(d.tiles.mean_global)} sub={<span className="nv-chip" style={{ background: gridLevel(d.tiles.mean_global).bg }}>{gridLevel(d.tiles.mean_global).label}</span>} proof="mean_global" />
            <Tile label="Measured customers below 65" value={fmtShare(d.tiles.share_below_65)} sub={`${fmtInt(d.tiles.below_65)} of ${fmtInt(d.tiles.measured)} measured`} proof="share_below_65" />
            <Tile label="Coverage" value={fmtShare(d.tiles.coverage)} sub={`${fmtInt(d.tiles.partial)} partial, ${fmtInt(d.tiles.not_evaluated)} not evaluated`} />
            <Tile label="Expected churners" value={fmtInt(d.tiles.churn_expected)} sub={`${fmtTnd(d.tiles.value_at_risk_tnd)} value at risk over 12 months`} proof="churn_expected" />
            <Tile label="Silent sufferers" value={fmtInt(d.tiles.silent_below_65)} sub={d.tiles.silent_per_complaining ? `${d.tiles.silent_per_complaining} for every complaining customer below 65` : null} />
            <Tile label="Sites below 65 (30 days)" value={fmtInt(d.tiles.sites_below_65_30d)} sub="site QoS, last 30 KPI days" />
          </div>

          <div className="row g-3 mt-1">
            <div className="col-lg-5">
              <h2 className="nv-h3">Brief grid (measured customers)</h2>
              <div className="nv-gridbar">
                {GRID.map((g) => { const n = d.grid.find((x) => x.id === g.id)?.n || 0; const pct = d.tiles.measured ? n / d.tiles.measured : 0
                  return <div key={g.id} style={{ flex: Math.max(pct, 0.02), background: g.bg, color: g.fg }} title={`${g.label}: ${fmtInt(n)}`}>{Math.round(pct * 100)} %</div> })}
              </div>
              <div className="nv-caption">{GRID.map((g) => g.label).join(' · ')}</div>
              <h2 className="nv-h3 mt-3">By product line</h2>
              <table className="table table-sm nv-table">
                <thead><tr><th /><th className="text-end">Customers</th><th className="text-end">Measured</th><th className="text-end">Global</th><th className="text-end">Below 65</th><th className="text-end">QoE</th><th className="text-end">QoS</th><th className="text-end">Behaviour</th></tr></thead>
                <tbody>{d.by_product.map((p) => (
                  <tr key={p.product}><td>{p.product === 'maxbox' ? 'Maxbox' : 'Mobile'}{p.product === 'mobile' ? <span className="nv-badge">sample</span> : null}</td>
                    <td className="text-end">{fmtInt(p.customers)}</td><td className="text-end">{fmtInt(p.measured)}</td><td className="text-end">{fmtScore(p.mean_global)}</td>
                    <td className="text-end">{fmtShare(p.share_below_65)}</td><td className="text-end">{fmtScore(p.mean_qoe)}</td><td className="text-end">{fmtScore(p.mean_qos)}</td><td className="text-end">{fmtScore(p.mean_behaviour)}</td></tr>
                ))}</tbody>
              </table>
              <h2 className="nv-h3">Probable causes below 65</h2>
              <div className="nv-gridbar">
                {d.verdicts.map((v) => { const tot = d.verdicts.reduce((a, b) => a + b.n, 0)
                  return <div key={v.verdict} style={{ flex: v.n / tot, background: VERDICTS[v.verdict]?.colour }} title={`${v.verdict}: ${fmtInt(v.n)}`}>{VERDICTS[v.verdict]?.label} {Math.round((100 * v.n) / tot)} %</div> })}
              </div>
              <h2 className="nv-h3 mt-3">Worst governorates</h2>
              <ul className="nv-bullets">{d.worst_governorates.map((g) => <li key={g.zone_id}>{g.zone_name}: {fmtShare(g.share_below_65)} below 65 ({fmtInt(g.measured)} measured)</li>)}</ul>
            </div>
            <div className="col-lg-7">
              <h2 className="nv-h3">Heartbeat</h2>
              <Timeline />
              <h2 className="nv-h3 mt-3">Action plan: top sites</h2>
              {!plan ? <Loading lines={3} /> : (
                <>
                  <div className="nv-caption">{plan.rule}</div>
                  <table className="table table-sm nv-table">
                    <thead><tr><th>#</th><th>Site</th><th className="text-end">N below 65</th><th className="text-end">Rec</th><th className="text-end">P</th><th>Recommended fix</th></tr></thead>
                    <tbody>{plan.rows.map((r) => <tr key={r.site_code}><td>{r.rank}</td><td>{r.site_code} · {r.deleg_name}</td><td className="text-end">{r.n}</td><td className="text-end">{r.rec}</td><td className="text-end">{r.p}</td><td>{r.action.label}</td></tr>)}</tbody>
                  </table>
                  <Link href="/priorities" className="btn btn-sm btn-outline-secondary">All priorities</Link>
                </>
              )}
            </div>
          </div>
        </>
      )}
    </AppLayout>
  )
}
