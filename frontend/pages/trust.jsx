import { useState } from 'react';
import { useRouter } from 'next/router';
import Layout from '@/components/layout/Layout';
import Segmented from '@/components/fx/Segmented';
import How from '@/components/ui/How';
import { useApi } from '@/lib/useApi';
import { GRID, num, pct } from '@/lib/format';
import { Async, Empty } from '@/components/ui/States';
import { Bone, HowScoresSkeleton, ListSkeleton, ModelsSkeleton } from '@/components/ui/Skeleton';

const TECH = { '4g': '4G', '5g': '5G', '3g': '3G', '2g': '2G' };
const USAGE = { voice: 'Voice calls', data: 'Mobile data', video: 'Video', access: 'Home internet (Maxbox)' };
const PART = { behaviour: ['Behaviour', 'How the line is used: usage, top-ups, stability'], qos: ['Network', 'How well the home site performs'], qoe: ['Experience', 'What the customer actually lived: calls, data, video'] };
const SRC = (s) => (s && String(s).startsWith('brief') ? 'From the brief' : 'Our choice');

// plain words for the checks the pipeline writes; anything else is shown as written
const FRIENDLY = [
  [/QoE available/i, 'Customers with an experience measure'],
  [/QoE not measured/i, 'Customers with no experience measure yet'],
  [/without a home site/i, 'Customers with no home site'],
  [/^Join customer home site/i, 'Customers linked to a known site'],
  [/^Join complaint/i, 'Contacts linked to a customer'],
];
const friendly = (c) => (FRIENDLY.find(([re]) => re.test(c)) || [null, c])[1];
// a high rate is good for joins and coverage, bad for missing values, duplicates, "without", "not measured"
const isBadWhenHigh = (c) => c.section === 'missing' || c.section === 'duplicates' || /without|not measured/i.test(c.check);
const status = (c) => {
  if (c.rate == null) return 'info';
  return (isBadWhenHigh(c) ? c.rate <= 5 : c.rate >= 90) ? 'ok' : 'watch';
};
const SECTIONS = { volumes: 'Volumes', missing: 'Missing values', duplicates: 'Duplicates', join: 'Links between tables', geography: 'Sites placed on the map' };

function Mark({ s }) {
  const d = { ok: 'M4.5 8.5l2.2 2.2 4.8-5.2', watch: 'M8 4.6v4.2M8 11.3v.1', info: 'M8 7.4v4M8 4.9v.1' }[s];
  return <span className={`nv-tmark ${s}`} aria-label={{ ok: 'Passed', watch: 'To watch', info: 'Information' }[s]}><svg viewBox="0 0 16 16"><path d={d} /></svg></span>;
}

/** The answer first: can the figures on the other pages be trusted, in four plain statements. */
function Verdict({ quality, drift, models, audit }) {
  const checks = quality?.checks || [];
  const measured = checks.find((c) => /QoE available/i.test(c.check));
  // coverage has its own statement above: the "data checks" count is about the links and the cleaning
  const rest = checks.filter((c) => c.rate != null && !/QoE (available|not measured)/i.test(c.check));
  const watch = rest.filter((c) => status(c) === 'watch');
  const d = drift?.available ? drift.summary : null;
  const items = [
    measured && {
      s: measured.rate >= 90 ? 'ok' : 'watch', k: 'Customers measured', v: pct(measured.rate, 0),
      t: `${num(measured.of - measured.value)} have no experience measure yet: scored on behaviour and network, never counted in averages.`,
    },
    {
      s: watch.length ? 'watch' : 'ok', k: 'Data checks', v: `${rest.length - watch.length} of ${rest.length} pass`,
      t: watch.length ? `To watch: ${watch.slice(0, 2).map((c) => friendly(c.check).toLowerCase()).join(', ')}.` : 'Customers, sites and contacts link up as they should.',
    },
    d && {
      s: d.inside_range_pct >= 80 ? 'ok' : 'watch', k: 'Network forecast', v: pct(d.inside_range_pct, 0),
      t: `of test days fell inside the forecast range, across ${num(d.sites)} sites. ${d.alerts ? `${num(d.alerts)} sites missed by a wide margin.` : 'No site missed by a wide margin.'}`,
    },
    {
      s: models?.models?.length ? 'ok' : 'info', k: 'Models', v: models?.models?.length ? num(models.models.length) : 'None yet',
      t: models?.models?.length ? 'Each has a card with its held-out scores against a simple baseline.' : 'Model cards appear here when the models are trained.',
    },
    {
      s: 'info', k: 'Logged actions', v: num(audit?.length || 0),
      t: 'Every export, action and status change is written down with its time.',
    },
  ].filter(Boolean);
  // while a figure is still on its way, draw its skeleton: never a made-up "0" or "None yet"
  const waiting = { 'Data checks': !quality, Models: !models, 'Logged actions': !audit };
  return (
    <section className="nv-trust-top" aria-label="Can these figures be trusted?">
      <div className="nv-trust-q">
        <h2>Can you trust these figures?</h2>
        <p>What the app knows, what it does not, and how each number is made. Nothing is averaged in without being measured.</p>
      </div>
      <div className="nv-trust-grid">
        {items.map((x) => (
          <div key={x.k} className="nv-trust-item">
            <div className="k">{waiting[x.k] ? <Bone w={14} h={14} r={999} style={{ marginRight: 6 }} /> : <Mark s={x.s} />}{x.k}</div>
            {waiting[x.k] ? (
              <div aria-busy="true" style={{ display: 'grid', gap: 9, marginTop: 8 }}><Bone w="55%" h={26} r={7} /><Bone w="90%" h={10} /><Bone w="65%" h={10} /></div>
            ) : (
              <>
                <div className="v">{x.v}</div>
                <p>{x.t}</p>
              </>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}

/** The score, read as a picture: the grade scale, the three parts and their weights, then the usages. */
function HowScores({ f }) {
  const w = f.global.weights || {};
  const levels = [...f.grid.levels].reverse(); // critical → very good, left to right
  return (
    <div className="nv-howscore">
      <section>
        <h3>The grade of a score</h3>
        <p className="lead">Every score runs from 0 to 100 and falls in one of five grades. 65 is the line: below it, a customer counts as unhappy.</p>
        <div className="nv-grade" role="img" aria-label={levels.map((l, i) => `${l.label} from ${l.min}${levels[i + 1] ? ` to ${levels[i + 1].min}` : ' to 100'}`).join(', ')}>
          {levels.map((l, i) => {
            const to = levels[i + 1]?.min ?? 100;
            return (
              <div key={l.label} style={{ flex: to - l.min, '--c': GRID.find((g) => g.label === l.label)?.c || l.colour }}>
                <span className="bar" />
                <b>{l.label}</b>
                <small>{l.min === 0 ? 'below 50' : `${l.min} – ${to === 100 ? 100 : to - 1}`}</small>
              </div>
            );
          })}
        </div>
      </section>

      <section>
        <h3>What a customer's score is made of</h3>
        <div className="nv-wparts">
          {['behaviour', 'qos', 'qoe'].map((k) => (
            <div key={k} className="nv-wpart">
              <div className="pw"><b>{Math.round((w[k] || 0) * 100)}</b><small>%</small></div>
              <div><b>{PART[k][0]}</b><p>{PART[k][1]}</p></div>
              <span className="track"><i style={{ width: `${(w[k] || 0) * 100}%` }} /></span>
            </div>
          ))}
        </div>
        <p className="note">When experience is not measured yet, the score uses behaviour and network only, and the customer is left out of every average.</p>
      </section>

      <section>
        <h3>How experience is measured</h3>
        <p className="lead">Each usage is scored on a few dimensions. Open one to see where good ends and bad begins.</p>
        <div className="nv-qdims">
          {Object.entries(f.qoe.usages).map(([u, def]) => (
            <details key={u} className="nv-qdim">
              <summary>
                <b>{USAGE[u] || u}</b>
                <span className="dims">{def.dimensions.map((d) => <span key={d.name}>{d.name}<i>{d.weight} %</i></span>)}</span>
                {def.proxy && <span className="nv-soft">estimated</span>}
                <svg className="chev" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" /></svg>
              </summary>
              <table className="nv-table">
                <thead><tr><th>Dimension</th><th className="num">Weight</th><th>Good</th><th>Degraded</th><th>Bad</th></tr></thead>
                <tbody>{def.dimensions.map((d) => (
                  <tr key={d.name}><td>{d.name}</td><td className="num">{d.weight} %</td><td>{d.good || '—'}</td><td>{d.degraded || '—'}</td><td>{d.bad || '—'}</td></tr>
                ))}</tbody>
              </table>
              <div className="caption mt-2">{SRC(def.source)}{def.proxy ? ' · estimated from related measures, the exact one is not in the data' : ''}</div>
            </details>
          ))}
        </div>
        <p className="note">A customer's experience weighs each usage by how much they use it: {Object.entries(f.qoe.customer_weights).map(([p, ws]) => `${p === 'maxbox' ? 'Maxbox' : 'mobile'} ${Object.entries(ws).map(([k, v]) => `${k} ${v} %`).join(', ')}`).join('; ')}.</p>
      </section>

      <How label="Technical details: formulas, network rules, thresholds">
        <TechDetails f={f} />
      </How>
    </div>
  );
}

// typeset maths: words for variables, tabular numbers, real fractions; built from the API's numbers, never pasted strings
const V = ({ children }) => <span className="v">{children}</span>;
const Nn = ({ children }) => <span className="n">{children}</span>;
const Op = ({ children }) => <span className="o">{children}</span>;
const Frac = ({ top, bottom }) => <span className="nv-math-frac"><span>{top}</span><span>{bottom}</span></span>;
const w = (v, d) => (v == null ? '?' : d ? (+v).toFixed(d) : String(+(+v).toFixed(2)));
const dec = (v) => (String(+(+v).toFixed(2)).split('.')[1] || '').length;
const Times = () => <span className="x">×</span>;
const C = () => <i className="c">c</i>;
// one number of decimals per equation so the weights line up (0.40, 0.35, 0.25)
const Sum = ({ terms }) => {
  const d = Math.max(...terms.map(([k]) => (k == null ? 0 : dec(k))));
  return terms.map(([k, label], i) => <span key={label} className="t">{i > 0 && <Op>+</Op>}<Nn>{w(k, d)}</Nn><Times /><V>{label}</V></span>);
};

function Formula({ name, src, children, notes = [] }) {
  return (
    <div className="nv-math-row">
      <div className="nv-math-name">{name}{src && <span className="nv-soft">{src}</span>}</div>
      <div>
        {children}
        {notes.filter(Boolean).map((n, i) => <p key={i} className="nv-math-note">{n}</p>)}
      </div>
    </div>
  );
}

function TechDetails({ f }) {
  const [tech, setTech] = useState('4g');
  const rules = f.qos?.kpi_rules;
  const gw = f.global?.weights || {};
  const fw = f.qos?.family_weights || {};
  const qp = f.qos?.params || {};
  // draw the re-weighted fraction only when the config says the score is divided; otherwise quote what it says
  const known = gw.behaviour != null && gw.qos != null && /\//.test(f.global.partial || '');
  return (
    <div className="nv-tech">
      <div className="nv-math">
        <Formula name="Global score" src={SRC(f.global.source)}
          notes={['Behaviour, network and experience are each scored from 0 to 100.', !known && f.global.partial]}>
          <div className="nv-math-eq"><V>Global</V><Op>=</Op><Sum terms={[[gw.behaviour, 'Behaviour'], [gw.qos, 'Network'], [gw.qoe, 'Experience']]} /></div>
          {known && (
            <div className="nv-math-eq alt">
              <span className="when">Experience not measured</span>
              <V>Global</V><Op>=</Op>
              <Frac top={<Sum terms={[[gw.behaviour, 'Behaviour'], [gw.qos, 'Network']]} />} bottom={<Nn>{w(gw.behaviour + gw.qos)}</Nn>} />
              <span className="when">and left out of every average</span>
            </div>
          )}
        </Formula>

        <Formula name="Indicator note" src={SRC(f.indicator_note.source)}
          notes={['Counts of sessions or calls: good, degraded, and all those that could be judged (eligible).']}>
          <div className="nv-math-eq"><V>Note</V><Op>=</Op><Nn>100</Nn><Times />
            <Frac top={<><V>Good</V><Op>+</Op><Nn>0.5</Nn><Times /><V>Degraded</V></>} bottom={<V>Eligible</V>} />
          </div>
        </Formula>

        {f.qos && (
          <Formula name="Site network score" src={SRC(f.qos.source)}
            notes={[qp.cause_below != null && `Probable cause: the family with the lowest note, when it is under ${qp.cause_below}.`]}>
            <div className="nv-math-eq"><V>Site network</V><Op>=</Op><Sum terms={[[fw.availability, 'Availability'], [fw.saturation, 'Saturation'], [fw.coverage, 'Coverage']]} /></div>
          </Formula>
        )}

        {f.qos?.customer && (
          <Formula name="Customer network score" src="Our choice"
            notes={[<>Cell <C /> runs over the cells the customer used. Without sessions, the home site is used; without a home site, the customer is not evaluated.</>]}>
            <div className="nv-math-eq"><V>Customer network</V><Op>=</Op>
              <span className="nv-math-sum">Σ<sub><C /></sub></span>
              <V>Share of sessions on <C /></V><Times /><V>Network score of <C /></V>
            </div>
          </Formula>
        )}

        {qp.weeks != null && (
          <Formula name="Recurrence" src="Our choice"
            notes={[`A week is degraded when the site is under ${qp.degraded_below} on at least ${qp.degraded_days} days.`]}>
            <div className="nv-math-eq"><V>Rec</V><Op>=</Op>
              <Frac top={<V>Degraded weeks among the last {qp.weeks}</V>} bottom={<Nn>{qp.weeks}</Nn>} />
              <span className="when">from 0 to 1</span>
            </div>
          </Formula>
        )}

        <Formula name="Minimum evidence" src="Our choice">
          <div className="nv-math-evid">
            {Object.entries(f.minimum_evidence).map(([k, v]) => <span key={k}><b>{v.value}</b>{k.replace('_', ' ')}</span>)}
            <span className="when">needed before a usage is scored</span>
          </div>
        </Formula>
      </div>

      {f.triage && <Formula name="Who owns the problem" src="Our choice"><p className="nv-math-prose">
        A customer is triaged when their experience is under {f.triage.bad_qoe}. <b>Network</b> when their network score is under {f.triage.qos_bad_below}, or their
        neighbours on the same cell (at least {f.triage.min_peers}) average under {f.triage.peers_bad_below}. <b>Device</b> when the model puts their device {Math.abs(f.triage.device_effect_below)} points or more below those neighbours.</p></Formula>}
      {f.quadrant && <Formula name="Network or experience chart" src="Our choice"><p className="nv-math-prose">
        The network counts as fine from {f.quadrant.qos_green_from}; a site's customers count as unhappy from {Math.round(f.quadrant.pain_share_from * 100)} % below 65; only sites with at least {f.quadrant.min_customers} measured customers are drawn.</p></Formula>}

      {rules && (
        <div className="nv-math-rules">
          <div className="d-flex align-items-center gap-2 mb-2"><b>Network KPI rules</b>
            <span className="nv-seg sm ms-2" role="group" aria-label="Technology">
              {Object.keys(rules).map((t) => <button key={t} type="button" className={tech === t ? 'on' : ''} onClick={() => setTech(t)}>{TECH[t] || t}</button>)}
            </span>
          </div>
          <table className="nv-table">
            <thead><tr><th>Family</th><th>KPI</th><th>Good</th><th>Degraded</th><th>Bad</th></tr></thead>
            <tbody>{rules[tech].map((r) => (
              <tr key={r.column}><td className="text-capitalize caption">{r.family}</td><td>{r.kpi}</td><td>{r.good}</td><td>{r.degraded}</td><td>{r.bad}</td></tr>
            ))}</tbody>
          </table>
          <div className="caption mt-2">Each KPI gives a note per cell and day (good 1, degraded 0.5, bad 0), weighted by users, then averaged per family.</div>
        </div>
      )}
      {f.source && <div className="caption mt-3">Source: {f.source}</div>}
    </div>
  );
}

function Checks({ d }) {
  let last = null;
  return (
    <>
      <ul className="nv-checks">
        {d.checks.map((c) => {
          const head = c.section && c.section !== last ? (last = c.section, <li key={`h${c.section}`} className="sec">{SECTIONS[c.section] || c.section}</li>) : null;
          return [head, (
            <li key={`${c.section || ''}${c.check}`}>
              <Mark s={status(c)} />
              <span className="t"><b>{friendly(c.check)}</b>{c.note && <small>{c.note}</small>}</span>
              <span className="n">{num(c.value)}{c.of != null && <small> of {num(c.of)}</small>}</span>
              <span className="r">{c.rate != null ? pct(c.rate) : ''}</span>
            </li>
          )];
        })}
      </ul>
      <How label="Tables the app reads">
        <div className="caption">{d.source ? `Source: ${d.source}. ` : ''}{d.tables.map((t) => `${t.table.replace(/^m_/, '')} (${num(t.rows)} rows)`).join(' · ')}</div>
      </How>
    </>
  );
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


const TABS = [['scores', 'How scores work'], ['data', 'Data checks'], ['models', 'Models'], ['log', 'Activity log']];

export default function Trust() {
  const router = useRouter();
  const tab = TABS.some(([k]) => k === router.query.tab) ? router.query.tab : 'scores';
  const setTab = (t) => router.replace({ pathname: '/trust', query: t === 'scores' ? {} : { tab: t } }, undefined, { shallow: true });
  const quality = useApi('/quality');
  const formulas = useApi('/formulas');
  const models = useApi('/models');
  const audit = useApi('/audit', { limit: 50 });
  const drift = useApi('/drift', { limit: 1 });
  return (
    <Layout title="Trust" filters={false}>
      <Verdict quality={quality.data} drift={drift.data} models={models.data} audit={audit.data} />
      <div className="nv-box">
        <div className="nv-trust-tabs">
          <Segmented label="Section" value={tab} onChange={setTab} options={TABS} />
        </div>
        {tab === 'scores' && <Async q={formulas} skeleton={<HowScoresSkeleton />}>{(f) => <HowScores f={f} />}</Async>}
        {tab === 'data' && <Async q={quality} skeleton={<ListSkeleton rows={8} label="Loading the data checks" />}>{(d) => <Checks d={d} />}</Async>}
        {tab === 'models' && (
          <Async q={models} skeleton={<ModelsSkeleton />}>
            {(d) => (d.models.length === 0 ? <Empty title="No model card yet" icons={['model_training', 'fact_check', 'insights']}>Each model publishes its card here when it is trained: the data it learned from, its scores on data it never saw, and its limits.</Empty> : (
              <>
                {d.models.map((m) => <ModelCard key={m.id} m={m} />)}
                <div className="caption">{d.note}</div>
              </>
            ))}
          </Async>
        )}
        {tab === 'log' && (
          <Async q={audit} skeleton={<ListSkeleton rows={7} label="Loading the activity log" />}>
            {(rows) => (rows.length === 0 ? <Empty title="Nothing logged yet" icons={['download', 'history', 'add_task']}>Every export, action and status change is written here, with when it happened.</Empty> : (
              <ul className="nv-log nv-scroll">
                {rows.map((r, i) => {
                  const { ts, event, ...rest } = r;
                  const [label, icon] = EVENTS[event] || [event, 'info'];
                  return (
                    <li key={i}>
                      <span className="icon">{icon}</span>
                      <span className="t"><b>{label}</b><small>{auditLine(event, rest)}</small></span>
                      <time dateTime={ts}>{ts.slice(0, 16).replace('T', ' ')}</time>
                    </li>
                  );
                })}
              </ul>
            ))}
          </Async>
        )}
      </div>
    </Layout>
  );
}
