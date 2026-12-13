import { Fragment, useState } from 'react';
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
        {f.qos && <><dt>Site QoS <Tag>{f.qos.source || 'team'}</Tag></dt><dd><code>{f.qos.formula}</code>
          {f.qos.probable_cause && <div className="caption">Probable cause: {f.qos.probable_cause}.</div>}
          {f.qos.recurrence && <div className="caption">Recurrence: {f.qos.recurrence}.</div>}</dd></>}
        {f.triage && <><dt>Triage <Tag>team</Tag></dt><dd className="caption">
          A customer is triaged when QoE is under {f.triage.bad_qoe}. Network when their network score is under {f.triage.qos_bad_below} or their
          same-cell peers (at least {f.triage.min_peers}) average under {f.triage.peers_bad_below}; device when the model's shrunk gap to peers is
          {' '}{f.triage.device_effect_below} points or worse.</dd></>}
        {f.quadrant && <><dt>Quadrant <Tag>team</Tag></dt><dd className="caption">Network green from {f.quadrant.qos_green_from}; customers angry from {Math.round(f.quadrant.pain_share_from * 100)} % below 65; sites with at least {f.quadrant.min_customers} measured customers.</dd></>}
        <dt>QoE usage weights</dt>
        <dd>{Object.entries(f.qoe.customer_weights).map(([p, w]) => <div key={p}>{p}: {Object.entries(w).map(([u, v]) => `${u} ${v} %`).join(' · ')}</div>)}</dd>
        <dt>Minimum evidence <Tag>team</Tag></dt>
        <dd>{Object.entries(f.minimum_evidence).map(([k, v]) => <div key={k}>{k.replace('_', ' ')}: at least {v.value}</div>)}</dd>
      </dl>
      {f.source && <div className="caption mt-2">Source: {f.source}.</div>}
    </>
  );
}

const TECH = { '4g': '4G', '5g': '5G', '3g': '3G', '2g': '2G' };

/** KPI rules of the network score, per technology (good / degraded / bad), from the pipeline's thresholds. */
function NetworkRules({ f }) {
  const [tech, setTech] = useState('4g');
  const rules = f.qos?.kpi_rules;
  if (!rules) return null;
  return (
    <div className="nv-box">
      <h2><span className="icon">cell_tower</span>Network KPI rules
        <div className="ms-auto nv-seg" role="group" aria-label="Technology">
          {Object.keys(rules).map((t) => <button key={t} type="button" className={tech === t ? 'on' : ''} onClick={() => setTech(t)}>{TECH[t] || t}</button>)}
        </div>
      </h2>
      <table className="nv-table">
        <thead><tr><th>Family</th><th>KPI</th><th>Good</th><th>Degraded</th><th>Bad</th></tr></thead>
        <tbody>{rules[tech].map((r) => (
          <tr key={r.column}><td className="text-capitalize caption">{r.family}</td><td>{r.kpi}<div className="caption mono">{r.column}</div></td><td>{r.good}</td><td>{r.degraded}</td><td>{r.bad}</td></tr>
        ))}</tbody>
      </table>
      <div className="caption mt-2">Each KPI gives a note per cell and day (good 1, degraded 0.5, bad 0), weighted by users, then averaged per family.</div>
    </div>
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

/** One model card: task, validation, held-out scores against a baseline, gate, calibration. */
function ModelCard({ m }) {
  const failed = m.gate && m.gate.toLowerCase().startsWith('failed');
  const cal = m.calibration?.filter((c) => c.n > 0);
  return (
    <details className="nv-model">
      <summary>
        <span className="icon">model_training</span>
        <span className="flex-grow-1"><b>{m.name}</b><small>{m.task}</small></span>
        {m.metrics[0]?.value != null && <span className="nv-model-score">{m.metrics[0].value}<small>{m.metrics[0].label}</small></span>}
        <span className="icon chev">expand_more</span>
      </summary>
      <div className="nv-model-body">
        <div className="caption mb-2">{m.validation}{m.written_at ? ` · card written ${m.written_at}` : ''}{m.features ? ` · ${m.features} features` : ''}</div>
        <table className="nv-table mb-2">
          <thead><tr><th>Held-out score</th><th className="num">Model</th><th className="num">Baseline</th></tr></thead>
          <tbody>{m.metrics.map((x) => <tr key={x.label}><td>{x.label}</td><td className="num"><strong>{x.value ?? '—'}</strong></td><td className="num caption">{x.baseline ?? '—'}</td></tr>)}</tbody>
        </table>
        {m.gate && <div className={`nv-gate ${failed ? 'bad' : 'ok'}`}><span className="icon">{failed ? 'block' : 'check_circle'}</span><span><b>Gate A {failed ? 'failed' : 'passed'}.</b> {m.gate.replace(/^(failed|passed):\s*/i, '')}</span></div>}
        {cal?.length > 0 && (
          <div className="mt-2">
            <div className="caption mb-1">Calibration, 10 deciles (predicted vs observed churn rate)</div>
            <div className="nv-calib">{cal.map((c, i) => (
              <div key={i} title={`predicted ${(c.predicted * 100).toFixed(2)} % · observed ${(c.observed * 100).toFixed(2)} % · ${c.n} lines`}>
                <i style={{ height: `${Math.min(100, c.predicted * 300)}%` }} className="p" /><i style={{ height: `${Math.min(100, c.observed * 300)}%` }} className="o" />
              </div>
            ))}</div>
            <div className="nv-legend mt-1"><span><span className="nv-dot" style={{ background: '#ff7900' }} />Predicted</span><span><span className="nv-dot" style={{ background: '#4fc3f7' }} />Observed</span></div>
          </div>
        )}
        {m.top_features?.length > 0 && <div className="caption mt-2">Strongest inputs: {m.top_features.filter(Boolean).join(' · ')}</div>}
        {m.note && <div className="caption mt-1">{m.note}</div>}
      </div>
    </details>
  );
}

const SECTIONS = { volumes: 'Volumes', missing: 'Missing values', duplicates: 'Duplicates', join: 'Joins, both directions', geography: 'Sites placed on the map' };
// a high rate is good for joins, bad for missing values and duplicates
const rateColour = (c) => {
  const bad = c.section === 'missing' || c.section === 'duplicates' || /without/i.test(c.check);
  const ok = bad ? c.rate <= 5 : c.rate >= 90;
  return ok ? 'var(--text)' : 'var(--orange-2)';
};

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
                    <tbody>{d.checks.map((c, i) => (
                      <Fragment key={`${c.section || ''}${c.check}`}>
                        {c.section && c.section !== d.checks[i - 1]?.section && <tr className="nv-qsec"><td colSpan={4}>{SECTIONS[c.section] || c.section}</td></tr>}
                        <tr>
                          <td>{c.check}{c.note && <div className="caption">{c.note}</div>}</td>
                          <td className="num">{num(c.value)}</td><td className="num">{c.of != null ? num(c.of) : ''}</td>
                          <td className="num">{c.rate != null && <strong style={{ color: rateColour(c) }}>{pct(c.rate)}</strong>}</td>
                        </tr>
                      </Fragment>
                    ))}</tbody>
                  </table>
                  <div className="caption">{d.source ? `Source: ${d.source}. ` : ''}Tables in the app: {d.tables.map((t) => `${t.table} (${num(t.rows)} rows)`).join(' · ')}</div>
                </>
              )}
            </Async>
          </div>
          <div className="nv-box">
            <h2><span className="icon">model_training</span>Models</h2>
            <Async q={models} lines={3}>
              {(d) => (d.models.length === 0 ? <Empty title="No model card yet" icons={['model_training', 'fact_check', 'insights']}>Each model publishes its card here when it is trained: data, metrics, limits.</Empty> : (
                <>
                  {d.models.map((m) => <ModelCard key={m.id} m={m} />)}
                  <div className="caption">{d.note}</div>
                </>
              ))}
            </Async>
          </div>
          <div className="nv-box">
            <h2><span className="icon">history</span>Audit log</h2>
            <Async q={audit} lines={6}>
              {(rows) => (rows.length === 0 ? <Empty title="Nothing logged yet" icons={['download', 'history', 'add_task']}>Every export, action and status change is written here, with who did it and when.</Empty> : (
                <div className="nv-scroll" style={{ maxHeight: 360 }}>
                  <table className="nv-table">
                    <thead><tr><th>Time (UTC)</th><th>Event</th><th>Detail</th></tr></thead>
                    <tbody>{rows.map((r, i) => {
                      const { ts, event, ...rest } = r;
                      const [label, icon] = EVENTS[event] || [event, 'info'];
                      return (
                        <tr key={i}>
                          <td className="text-nowrap mono">{ts.slice(0, 19).replace('T', ' ')}</td>
                          <td className="text-nowrap"><span className="icon" style={{ fontSize: 16, verticalAlign: -3, color: 'var(--muted)', marginRight: 6 }}>{icon}</span>{label}</td>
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
            <div className="caption">"brief" values come from the specification; "team" values are our own choices.</div>
          </div>
          {formulas.data && <NetworkRules f={formulas.data} />}
        </div>
      </div>
    </Layout>
  );
}
