import { useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/router';
import { api } from '@/lib/api';
import { useFilters } from '@/state/filters';
import ExportDialog from '@/components/ui/ExportDialog';
import ActionDialog from '@/components/ui/ActionDialog';

const SUGGESTIONS = [
  'Why is Kasserine red?',
  'Pourquoi Kasserine est rouge ?',
  'Which sites should we fix first in Monastir?',
  'Compare Sfax and Sousse.',
  'How many silent sufferers do we have, and what are they worth?',
  'Export high-value customers at churn risk in Sfax.',
  'What exactly will churn be in January?',
];
const TOOL_NAMES = {
  explain_zone: 'Explain a zone', explain_score: 'Explain a score', explain_churn: 'Explain churn risk', diagnose_customer: 'Diagnose a customer',
  get_network_cause: 'Network cause', compare: 'Compare zones', rank_sites: 'Rank sites', rank_customers: 'Rank customers',
  export_population: 'Prepare export', create_action: 'Prepare action', map_navigate: 'Move the map', set_filters: 'Set filters',
  query_metric: 'Query a metric', data_quality: 'Data quality', get_model_card: 'Model card',
};
const norm = (s) => String(s || '').normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
const govOfDeleg = (id) => String(id).slice(0, 4); // TN4255 -> TN42
const METRIC_LAYERS = { share: 'share', score: 'score', qoe: 'qoe', qos: 'qos', churn: 'churn', complaints: 'complaints', silent_sufferers: 'silent', forecast: 'forecast', technologies: 'tech' };

/** Agent filters (zone by name, value, churn_risk, silent) -> our filter store and URL query. */
function translate(filters, meta) {
  const store = {}; const query = {};
  if (filters.product) store.product = filters.product;
  if (filters.verdict) store.verdict = filters.verdict;
  if (filters.zone && norm(filters.zone) !== 'national') {
    const g = meta?.governorates?.find((x) => norm(x.name) === norm(filters.zone) || x.id === filters.zone);
    if (g) store.gov = g.id;
  }
  if (filters.value) query.value = filters.value;
  if (filters.churn_risk) query.churn_risk = filters.churn_risk;
  if (filters.max_qoe != null) query.max_qoe = filters.max_qoe;
  if (filters.silent_sufferers) query.silent = '1';
  if (filters.layer && METRIC_LAYERS[filters.layer]) query.metric = METRIC_LAYERS[filters.layer];
  return { store, query };
}

/** Apply ui_actions through the same store and routes as clicks. Returns a short list of what moved. */
function useApplyActions() {
  const router = useRouter();
  const { setFilter, meta } = useFilters();
  return (actions) => {
    const done = []; let target = null; let extra = {};
    (actions || []).forEach((a) => {
      if (a.type === 'set_filters') {
        const { store, query } = translate(a.filters || {}, meta);
        Object.entries(store).forEach(([k, v]) => setFilter(k, v));
        extra = { ...extra, ...query };
        if (Object.keys(store).length) done.push(`Filters: ${Object.entries(store).map(([k, v]) => `${k} ${v}`).join(', ')}`);
      } else if (a.type === 'map_navigate') {
        const q = a.level === 'governorate' ? { g: a.id } : a.level === 'delegation' ? { g: govOfDeleg(a.id), d: a.id } : a.level === 'site' ? { s: a.id } : {};
        target = { pathname: '/zones', query: q }; done.push(`Map: ${a.level} ${a.id}`);
      } else if (a.type === 'compare') {
        target = { pathname: '/zones', query: { g: a.b, pin: a.a } }; done.push(`Compare ${a.a} with ${a.b}`);
      } else if (a.type === 'open_panel') {
        if (a.panel === 'customer') target = { pathname: '/customers', query: { ref: a.id } };
        else if (a.panel === 'site') target = { pathname: '/zones', query: { s: a.id } };
        else if (a.panel === 'twin') target = { pathname: '/priorities', query: { site: a.id, tab: 'twin' } };
        else if (a.panel === 'priorities') {
          // a governorate id (TN34) scopes the list through the shared governorate filter
          if (a.id && /^TN\d{2}$/.test(a.id)) setFilter('gov', a.id);
          target = { pathname: '/priorities', query: {} };
        }
        else if (a.panel === 'customers') target = { pathname: '/customers', query: {} };
        else if (a.panel === 'zone' && !target) target = { pathname: '/zones', query: { g: a.id } };
        if (a.panel !== 'zone') done.push(`Opened ${a.panel}${a.id ? ` ${a.id}` : ''}`);
      }
    });
    const unique = [...new Set(done)];
    done.length = 0; done.push(...unique);
    if (target || Object.keys(extra).length) {
      const t = target || (extra.metric && Object.keys(extra).length === 1 ? { pathname: '/zones', query: {} } : { pathname: '/customers', query: {} });
      const { metric, ...listFilters } = extra;
      const keep = t.pathname === '/customers' ? listFilters : (metric ? { metric } : {});
      router.push({ pathname: t.pathname, query: { ...t.query, ...keep } });
    }
    return done;
  };
}

function Answer({ m, onApprove }) {
  const r = m.response;
  return (
    <div className="nv-msg agent">
      <div className="nv-msg-text">{r.answer}</div>
      <div className="nv-msg-tags">
        {r.recorded && <span className="nv-tag-rec" title="Replayed answer: the language model was not reachable">recorded</span>}
        {r.provider && <span>{r.provider.split(':')[0]}</span>}
        {r.written_by && <span>{r.written_by === 'tool templates' ? 'worded by the tool' : 'worded by the model'}</span>}
        {r.seconds != null && <span>{r.seconds} s</span>}
      </div>
      {r.unsupported_numbers?.length > 0 && <div className="nv-msg-warn"><span className="icon">warning</span>Some figures were not found in the tool results: {r.unsupported_numbers.join(', ')}</div>}
      {m.applied?.length > 0 && <div className="nv-msg-moved"><span className="icon">near_me</span>{m.applied.join(' · ')}</div>}
      {r.pending_action && (
        <div className="nv-msg-pending">
          <div><b>{r.pending_action.type === 'export' ? 'Export waiting for approval' : 'Action waiting for approval'}</b>
            <small>{r.pending_action.type === 'export' ? `${r.pending_action.preview?.rows ?? '?'} customers previewed by the agent` : `${r.pending_action.preview?.fix} on ${r.pending_action.preview?.site}`}</small></div>
          <button type="button" className="btn btn-sm btn-primary" onClick={() => onApprove(r.pending_action)}><span className="icon">check</span>Review and approve</button>
        </div>
      )}
      {(r.trace?.length > 0 || r.proof?.length > 0) && (
        <details className="nv-trace">
          <summary><span className="icon">account_tree</span>Trace · {r.trace?.length || 0} tool call{r.trace?.length === 1 ? '' : 's'}</summary>
          {r.trace?.map((t, i) => (
            <div key={i} className="nv-trace-row">
              <span className={`icon ${t.ok ? 'ok' : 'ko'}`}>{t.ok ? 'check_circle' : 'error'}</span>
              <div><b>{TOOL_NAMES[t.tool] || t.tool}</b> <code>{t.tool}</code>
                <small>{Object.entries(t.args || {}).map(([k, v]) => `${k}=${typeof v === 'object' ? JSON.stringify(v) : v}`).join(', ') || 'no arguments'} · {t.ms} ms</small>
                {t.dropped_args_not_in_question && <small className="warn">dropped (not in the question): {Object.keys(t.dropped_args_not_in_question).join(', ')}</small>}
              </div>
            </div>
          ))}
          {r.proof?.map((p, i) => (
            <div key={`p${i}`} className="nv-trace-proof"><span className="icon">verified</span><div><b>{p.table}</b><small>{p.formula}</small><small>{p.period}{p.filters && Object.keys(p.filters).length ? ` · ${Object.entries(p.filters).map(([k, v]) => `${k}: ${v}`).join(', ')}` : ''}</small></div></div>
          ))}
        </details>
      )}
    </div>
  );
}

/** The agent drawer, present on every screen (workflow 8). */
export default function AgentDrawer() {
  const [open, setOpen] = useState(false);
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [approve, setApprove] = useState(null);
  const [toast, setToast] = useState(null);
  const apply = useApplyActions();
  const { meta } = useFilters();
  const end = useRef(null);
  const input = useRef(null);

  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }); }, [msgs, busy]);
  useEffect(() => { if (open) setTimeout(() => input.current?.focus(), 200); }, [open]);
  const askRef = useRef(null);
  useEffect(() => {
    // Ctrl/⌘K belongs to the command palette; the assistant is Ctrl/⌘J, or "Ask" from the palette.
    const key = (e) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'j') { e.preventDefault(); setOpen((o) => !o); } if (e.key === 'Escape') setOpen(false); };
    const onAsk = (e) => { setOpen(true); if (e.detail) askRef.current?.(e.detail); };
    window.addEventListener('keydown', key);
    window.addEventListener('nv:ask', onAsk);
    return () => { window.removeEventListener('keydown', key); window.removeEventListener('nv:ask', onAsk); };
  }, []);

  const ask = async (q) => {
    const question = (q ?? text).trim();
    if (!question || busy) return;
    setText(''); setBusy(true);
    setMsgs((m) => [...m, { role: 'user', text: question }]);
    try {
      const r = await api.post('/agent/chat', { question });
      const applied = apply(r.ui_actions);
      setMsgs((m) => [...m, { role: 'agent', response: r, applied }]);
    } catch (e) {
      setMsgs((m) => [...m, { role: 'agent', response: { answer: `The assistant failed: ${e.message}`, trace: [] } }]);
    }
    setBusy(false);
  };

  askRef.current = ask;

  const exportFilters = (f) => {
    const { store, query } = translate(f || {}, meta);
    return { ...store, ...query, silent: query.silent ? true : undefined };
  };

  return (
    <>
      {!open && (
        <button type="button" className="nv-agent-fab" onClick={() => setOpen(true)} title="Ask NetVision (Ctrl+J)" aria-keyshortcuts="Control+J Meta+J">
          <span className="beam" aria-hidden="true" /><span className="icon">auto_awesome</span><span>Ask</span>
        </button>
      )}
      <div className={`nv-agent${open ? ' open' : ''}`} role="dialog" aria-label="Ask NetVision">
        <header>
          <span className="icon">auto_awesome</span>
          <div><b>Ask NetVision</b><small>Answers come from tools on the data; every figure has a trace.</small></div>
          <div className="ms-auto d-flex gap-2">
            {msgs.length > 0 && <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => setMsgs([])}>Clear</button>}
            <button type="button" className="btn-close" aria-label="Close the assistant" onClick={() => setOpen(false)} />
          </div>
        </header>
        <div className="nv-agent-body">
          {msgs.length === 0 && (
            <div className="nv-agent-empty">
              <p>Ask in English or French. The assistant explains, moves the map and filters, and prepares exports or actions you approve.</p>
              <div className="nv-agent-sugg">{SUGGESTIONS.map((s) => <button key={s} type="button" onClick={() => ask(s)}>{s}</button>)}</div>
            </div>
          )}
          {msgs.map((m, i) => (m.role === 'user'
            ? <div key={i} className="nv-msg user">{m.text}</div>
            : <Answer key={i} m={m} onApprove={setApprove} />))}
          {busy && <div className="nv-msg agent"><span className="nv-typing"><i /><i /><i /></span></div>}
          <div ref={end} />
        </div>
        <form className="nv-agent-input" onSubmit={(e) => { e.preventDefault(); ask(); }}>
          <input ref={input} value={text} onChange={(e) => setText(e.target.value)} placeholder="e.g. Why is Kasserine red?" maxLength={400} />
          <button type="submit" className="btn btn-primary" disabled={busy || !text.trim()}><span className="icon">send</span></button>
        </form>
        <div className="nv-agent-foot">Complaint text is never sent to the model. Nothing is exported or created without your approval.</div>
      </div>
      {approve?.type === 'export' && (
        <ExportDialog name="agent_export" filters={exportFilters(approve.filters)} sort="priority"
          onClose={() => setApprove(null)} onDone={(n) => { setApprove(null); setToast(`${n} customers exported and logged`); setTimeout(() => setToast(null), 3500); }} />
      )}
      {approve?.type === 'create_action' && (
        <ActionDialog kind="site" target={approve.preview.site} title={`${approve.preview.fix} on ${approve.preview.site}`} owner={approve.preview.owner}
          detail={{ fix: approve.preview.fix, probable_cause: approve.preview.probable_cause, customers_below_65: approve.preview.customers_below_65, label: 'Proposed by the assistant' }}
          onClose={() => setApprove(null)} onDone={(r) => { setApprove(null); setToast(`Action #${r.id} created, to validate`); setTimeout(() => setToast(null), 3500); }} />
      )}
      {toast && <div className="nv-toast-agent"><span className="icon">check_circle</span>{toast}</div>}
    </>
  );
}
