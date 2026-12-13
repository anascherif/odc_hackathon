import Layout from '@/components/layout/Layout';
import { useApi } from '@/lib/useApi';
import { GRID, num, pct } from '@/lib/format';
import { Async, Empty } from '@/components/ui/States';
import { Tag } from '@/components/ui/Chips';

function Formulas({ f }) {
  return (
    <>
      <table className="nv-table mb-3">
        <thead><tr><th>Level</th><th>From</th><th>Colour</th></tr></thead>
        <tbody>{f.grid.levels.map((l) => (
          <tr key={l.label}><td>{l.label}</td><td className="mono">{l.min > 0 ? `≥ ${l.min}` : '< 50'}</td><td><span className="nv-chip" style={{ '--c': GRID.find((g) => g.label === l.label)?.c }}>{l.label}</span></td></tr>
        ))}</tbody>
      </table>
      <dl className="mb-0">
        <dt>Global score <Tag>{f.global.source}</Tag></dt><dd><code>{f.global.formula}</code><div className="caption">{f.global.partial}</div></dd>
        <dt>Indicator note <Tag>{f.indicator_note.source}</Tag></dt><dd><code>{f.indicator_note.formula}</code></dd>
        {f.qos && <><dt>Site QoS <Tag>{f.qos.source || 'team'}</Tag></dt><dd><code>{f.qos.formula}</code></dd></>}
        <dt>QoE usage weights</dt>
        <dd>{Object.entries(f.qoe.customer_weights).map(([p, w]) => <div key={p}>{p}: {Object.entries(w).map(([u, v]) => `${u} ${v} %`).join(' · ')}</div>)}</dd>
        <dt>Minimum evidence <Tag>team</Tag></dt>
        <dd>{Object.entries(f.minimum_evidence).map(([k, v]) => <div key={k}>{k.replace('_', ' ')}: at least {v.value}</div>)}</dd>
      </dl>
    </>
  );
}

function Usages({ f }) {
  return Object.entries(f.qoe.usages).map(([u, def]) => (
    <div key={u} className="mb-3">
      <h3 className="text-capitalize">{u} {def.proxy && <Tag>proxy</Tag>} <span className="caption fw-normal">{def.source}</span></h3>
      <table className="nv-table">
        <thead><tr><th>Dimension</th><th className="num">Weight</th><th>Good</th><th>Degraded</th><th>Bad</th></tr></thead>
        <tbody>{def.dimensions.map((d) => (
          <tr key={d.name}><td>{d.name}</td><td className="num">{d.weight}</td><td>{d.good || '—'}</td><td>{d.degraded || '—'}</td><td>{d.bad || '—'}</td></tr>
        ))}</tbody>
      </table>
    </div>
  ));
}

const EVENTS = {
  action_created: ['Action created', 'add_task'], action_status: ['Action moved', 'swap_horiz'],
  export_confirmed: ['Export', 'download'], export: ['Export', 'download'], view_saved: ['View saved', 'bookmark'],
};
const STATUS_TXT = { to_validate: 'to validate', in_progress: 'in progress', done: 'done', rejected: 'rejected' };

function auditLine(event, r) {
  if (event === 'action_created') return `#${r.id} · ${r.title} · ${r.owner}${r.detail?.label ? ` · ${r.detail.label}` : ''}`;
  if (event === 'action_status') return `#${r.id}: ${STATUS_TXT[r.old] || r.old} → ${STATUS_TXT[r.new] || r.new}`;
  if (event === 'view_saved') return `“${r.name}”`;
  if (event === 'export') return `${r.rows} customers · ${r.name}.csv · filters: ${Object.entries(r.filters || {}).filter(([, v]) => v != null && v !== '').map(([k, v]) => `${k}=${v}`).join(', ') || 'none'}`;
  return Object.entries(r).map(([k, v]) => `${k}: ${typeof v === 'object' ? JSON.stringify(v) : v}`).join(' · ');
}

export default function Trust() {
  const quality = useApi('/quality');
  const formulas = useApi('/formulas');
  const models = useApi('/models');
  const audit = useApi('/audit', { limit: 50 });
  return (
    <Layout title="Trust">
      <div className="row g-3">
        <div className="col-6">
          <div className="nv-box">
            <h2><span className="icon">database</span>Data quality</h2>
            <Async q={quality} lines={6}>
              {(d) => (
                <>
                  <table className="nv-table mb-3">
                    <thead><tr><th>Check</th><th className="num">Rows</th><th className="num">Of</th><th className="num">Rate</th></tr></thead>
                    <tbody>{d.checks.map((c) => <tr key={c.check}><td>{c.check}</td><td className="num">{num(c.value)}</td><td className="num">{num(c.of)}</td><td className="num"><strong style={{ color: c.rate >= 90 || c.check.includes('without') ? 'var(--text)' : 'var(--orange-2)' }}>{pct(c.rate)}</strong></td></tr>)}</tbody>
                  </table>
                  <div className="caption">Tables: {d.tables.map((t) => `${t.table} (${num(t.rows)} rows)`).join(' · ')}</div>
                </>
              )}
            </Async>
          </div>
          <div className="nv-box">
            <h2><span className="icon">model_training</span>Models</h2>
            <Async q={models} lines={3}>
              {(d) => (d.models.length === 0 ? <Empty>{d.note}</Empty> : d.models.map((m) => <div key={m.name}>{m.name}</div>))}
            </Async>
          </div>
          <div className="nv-box">
            <h2><span className="icon">history</span>Audit log</h2>
            <Async q={audit} lines={6}>
              {(rows) => (rows.length === 0 ? <Empty>Nothing logged yet.</Empty> : (
                <div className="nv-scroll" style={{ maxHeight: 360 }}>
                  <table className="nv-table">
                    <thead><tr><th>Time (UTC)</th><th>Event</th><th>Detail</th></tr></thead>
                    <tbody>{rows.map((r, i) => {
                      const { ts, event, ...rest } = r;
                      const [label, icon] = EVENTS[event] || [event, 'info'];
                      return (
                        <tr key={i}>
                          <td className="text-nowrap mono">{ts.slice(0, 19).replace('T', ' ')}</td>
                          <td className="text-nowrap"><span className="icon" style={{ fontSize: 16, verticalAlign: -3, color: 'var(--orange)', marginRight: 6 }}>{icon}</span>{label}</td>
                          <td className="caption">{auditLine(event, rest)}</td>
                        </tr>
                      );
                    })}</tbody>
                  </table>
                </div>
              ))}
            </Async>
          </div>
        </div>
        <div className="col-6">
          <div className="nv-box">
            <h2><span className="icon">functions</span>Formulas and thresholds</h2>
            <Async q={formulas} lines={10}>{(f) => <Formulas f={f} />}</Async>
          </div>
          <div className="nv-box">
            <h2><span className="icon">tune</span>QoE dimensions by usage</h2>
            <Async q={formulas} lines={10}>{(f) => <Usages f={f} />}</Async>
            <div className="caption">Source: config/thresholds.yaml. "brief" values come from the specification; "team" values are our own choices.</div>
          </div>
        </div>
      </div>
    </Layout>
  );
}
