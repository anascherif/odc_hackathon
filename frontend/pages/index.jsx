import Link from 'next/link';
import { useRouter } from 'next/router';
import Layout from '@/components/layout/Layout';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { num, pct, tnd, trend } from '@/lib/format';
import { Async } from '@/components/ui/States';
import { BucketChip, ScoreChip } from '@/components/ui/Chips';
import Tile from '@/components/ui/Tile';
import VerdictBar from '@/components/charts/VerdictBar';

const TILE_NOTES = {
  global: '0.4 behaviour + 0.2 QoS + 0.4 QoE',
  qoe: 'Measured customers only',
  qos: 'Site QoS of the home site',
  behaviour: 'Usage, recharges, stability',
};

export default function Executive() {
  const router = useRouter();
  const { filters, meta } = useFilters();
  const q = useApi('/dashboard', filters);

  return (
    <Layout title="Executive">
      <div className="nv-head">
        <div>
          <h1>How satisfied are our customers?</h1>
          <div className="caption">{meta?.period} · scores out of 100 · action threshold 65</div>
        </div>
      </div>
      <Async q={q} lines={16}>
        {(d) => (
          <>
            <div className="nv-tiles">
              {d.tiles.map((t) => (
                <Tile key={t.key} label={t.label} value={t.score} share={t.share_below_65} delta={t.trend}
                  coverage={t.key === 'qoe' ? d.national.coverage : null} note={TILE_NOTES[t.key]} />
              ))}
            </div>

            <div className="row g-3 mb-3">
              <div className="col-4">
                <div className="nv-box h-100">
                  <h2>Customers below 65</h2>
                  <div style={{ fontSize: '2rem', fontWeight: 700 }} className="mono">{num(d.national.below_65)}</div>
                  <div>{pct(d.national.share_below_65)} of {num(d.national.measured)} measured customers</div>
                  <div className="caption mt-2">{num(d.national.customers - d.national.measured)} customers not evaluated (no QoE): grey, never averaged.</div>
                </div>
              </div>
              <div className="col-4">
                <div className="nv-box h-100">
                  <h2>Value at risk</h2>
                  <div style={{ fontSize: '2rem', fontWeight: 700 }} className="mono">{tnd(d.national.priority_tnd)}</div>
                  <div>Sum of customer priorities</div>
                  <div className="caption mt-2">Expected churners: {num(d.national.churn_expected)} · P = value 12 months × churn probability × (1 + gravity)</div>
                </div>
              </div>
              <div className="col-4">
                <div className="nv-box h-100">
                  <h2>Who owns the problem?</h2>
                  <VerdictBar rows={d.verdicts} />
                  <div className="caption mt-2">Probable verdict of customers below 65.</div>
                </div>
              </div>
            </div>

            <div className="row g-3">
              <div className="col-5">
                <div className="nv-box">
                  <h2>Scores by product line</h2>
                  <table className="nv-table">
                    <thead><tr><th>Product</th><th className="num">Customers</th><th className="num">Global</th><th className="num">QoE</th><th className="num">QoS</th><th className="num">Behaviour</th></tr></thead>
                    <tbody>
                      {d.matrix.map((m) => (
                        <tr key={m.product}>
                          <td><strong>{m.product === 'maxbox' ? 'Maxbox' : 'Mobile'}</strong></td>
                          <td className="num">{num(m.customers)}</td>
                          {['global', 'qoe', 'qos', 'behaviour'].map((k) => <td key={k} className="num"><ScoreChip value={m[k]} /></td>)}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <div className="caption mt-2">Source: customer_scores · QoE coverage {pct(d.national.coverage)}</div>
                </div>
              </div>
              <div className="col-7">
                <div className="nv-box">
                  <div className="d-flex justify-content-between align-items-baseline"><h2>Governorates to look at first</h2><Link href="/zones">All zones ›</Link></div>
                  <table className="nv-table">
                    <thead><tr><th>Governorate</th><th className="num">Below 65</th><th className="num">Impacted</th><th className="num">Score</th><th className="num">Trend</th><th className="num">Value at risk</th></tr></thead>
                    <tbody>
                      {d.top_zones.map((z) => (
                        <tr key={z.id} className="click" onClick={() => router.push(`/zones?level=governorate&id=${z.id}`)}>
                          <td><strong>{z.name}</strong></td>
                          <td className="num"><BucketChip bucket={z.bucket} share={z.share_below_65} /></td>
                          <td className="num">{num(z.below_65)}</td>
                          <td className="num"><ScoreChip value={z.mean_score} /></td>
                          <td className="num mono">{trend(z.trend)}</td>
                          <td className="num">{tnd(z.priority_tnd)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <div className="caption mt-2">Ranked by share of measured customers below 65.</div>
                </div>
              </div>
            </div>
          </>
        )}
      </Async>
    </Layout>
  );
}
