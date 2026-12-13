import { useId, useState } from 'react';

// 21st "Tool Call Card" / "Tool Call" pattern: one row per tool the assistant ran, its inputs, time,
// outcome and the evidence behind it; a failure opens itself. Rebuilt on our tokens and icons.
const ICON = {
  explain_zone: 'location_on', explain_score: 'speed', explain_churn: 'trending_down', diagnose_customer: 'person_search',
  get_network_cause: 'cell_tower', compare: 'compare_arrows', rank_sites: 'format_list_numbered', rank_customers: 'groups',
  export_population: 'download', create_action: 'add_task', map_navigate: 'map', set_filters: 'filter_alt',
  query_metric: 'functions', data_quality: 'fact_check', get_model_card: 'model_training',
};
const fmtMs = (ms) => (ms == null ? '' : ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(1)} s`);

// JSON with keys, strings, numbers and literals told apart; everything else stays punctuation
function highlight(text) {
  const re = /("(?:\\.|[^"\\])*")(\s*:)?|\b(true|false|null)\b|(-?\d+(?:\.\d+)?)/g;
  const out = []; let last = 0; let m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index));
    const cls = m[1] ? (m[2] ? 'k' : 's') : m[3] ? 'l' : 'n';
    out.push(<span key={m.index} className={`t-${cls}`}>{m[1] || m[0]}</span>);
    if (m[2]) out.push(m[2]);
    last = re.lastIndex;
  }
  out.push(text.slice(last));
  return out;
}

function Copy({ text, label }) {
  const [done, setDone] = useState(false);
  return (
    <button type="button" className="nv-ts-copy" aria-label={done ? 'Copied' : `Copy ${label}`} title={done ? 'Copied' : 'Copy'}
      onClick={async () => { try { await navigator.clipboard.writeText(text); setDone(true); setTimeout(() => setDone(false), 1300); } catch (e) { /* no clipboard */ } }}>
      <span className="icon">{done ? 'check' : 'content_copy'}</span>
    </button>
  );
}

function Step({ t, proof, name, i }) {
  const id = useId();
  const failed = !t.ok;
  const [open, setOpen] = useState(failed);
  const args = t.args || {};
  const summary = Object.entries(args).map(([k, v]) => `${k} ${typeof v === 'object' ? JSON.stringify(v) : v}`).join(' · ') || 'no arguments';
  const json = JSON.stringify(args, null, 2);
  return (
    <div className="nv-ts" data-open={open || undefined} data-status={failed ? 'error' : 'ok'} style={{ '--i': i }}>
      <button type="button" className="nv-ts-head" aria-expanded={open} aria-controls={`${id}b`} onClick={() => setOpen(!open)}>
        <span className="nv-ts-icon" aria-hidden="true"><span className="icon">{ICON[t.tool] || 'build'}</span></span>
        <span className="nv-ts-main"><b>{name}</b><span className="nv-ts-sum" title={summary}>{summary}</span></span>
        <span className="nv-ts-status">
          <span className={`icon ${failed ? 'ko' : 'ok'}`} aria-label={failed ? 'failed' : 'done'}>{failed ? 'error' : 'check'}</span>{fmtMs(t.ms)}
        </span>
        <span className="icon nv-ts-chev" aria-hidden="true">expand_more</span>
      </button>
      <div className="nv-collapse" data-open={open || undefined} id={`${id}b`} inert={!open}>
        <div className="nv-collapse-clip">
          <div className="nv-ts-secs">
            {failed && <div className="nv-ts-err"><span className="icon">error</span><p>{t.error || 'The tool call failed.'}</p></div>}
            <div className="nv-ts-sec">
              <div className="nv-ts-sec-head"><span>Arguments</span><code>{t.tool}</code><Copy text={json} label="arguments" /></div>
              <pre className="nv-ts-code">{highlight(json)}</pre>
            </div>
            {t.dropped_args_not_in_question && <p className="nv-ts-note warn"><span className="icon">block</span>Dropped, not in the question: {Object.keys(t.dropped_args_not_in_question).join(', ')}</p>}
            {t.added_args_from_question && <p className="nv-ts-note"><span className="icon">add</span>Taken from the question: {Object.keys(t.added_args_from_question).join(', ')}</p>}
            {proof.map((p, k) => (
              <div key={k} className="nv-ts-proof">
                <span className="icon">verified</span>
                <div><b>{p.table}</b><small>{p.formula}</small>
                  <small>{p.period}{p.filters && Object.keys(p.filters).length ? ` · ${Object.entries(p.filters).map(([a, v]) => `${a}: ${v}`).join(', ')}` : ''}</small></div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

/** The assistant's tool calls as a folded group: stacked icons, count, failures and time; open for each step. */
export default function ToolSteps({ trace = [], proof = [], names = {}, running = false }) {
  const id = useId();
  const failed = trace.filter((t) => !t.ok).length;
  const [open, setOpen] = useState(failed > 0);
  if (running) {
    return (
      <div className="nv-tsg running" role="status" aria-live="polite">
        <div className="nv-tsg-head"><span className="nv-ts-spin" aria-hidden="true" /><span className="nv-shine" data-text="Using the data tools…">Using the data tools…</span></div>
      </div>
    );
  }
  if (!trace.length) return null;
  const ms = trace.reduce((s, t) => s + (t.ms || 0), 0);
  const seen = new Set();
  const evidence = (tool) => proof.filter((p) => p.tool === tool).filter((p) => { const k = JSON.stringify(p); if (seen.has(k)) return false; seen.add(k); return true; });
  return (
    <div className="nv-tsg" data-open={open || undefined}>
      <button type="button" className="nv-tsg-head" aria-expanded={open} aria-controls={`${id}l`} onClick={() => setOpen(!open)}>
        <span className="nv-tsg-stack" aria-hidden="true">
          {trace.slice(-3).map((t, i) => <span key={i} className="nv-ts-icon"><span className="icon">{ICON[t.tool] || 'build'}</span></span>)}
        </span>
        <span className="nv-tsg-title">
          Used {trace.length} tool{trace.length === 1 ? '' : 's'}
          {failed > 0 && <span className="ko"> · {failed} failed</span>}
          <span className="t"> · {fmtMs(ms)}</span>
          {proof.length > 0 && <span className="t"> · evidence attached</span>}
        </span>
        <span className="icon nv-ts-chev" aria-hidden="true">expand_more</span>
      </button>
      <div className="nv-collapse" data-open={open || undefined} id={`${id}l`} inert={!open}>
        <div className="nv-collapse-clip">
          <div className="nv-tsg-list">
            {trace.map((t, i) => <Step key={i} t={t} i={i} name={names[t.tool] || t.tool} proof={evidence(t.tool)} />)}
          </div>
        </div>
      </div>
    </div>
  );
}
