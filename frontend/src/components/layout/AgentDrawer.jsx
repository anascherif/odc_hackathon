import { useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/router';
import { api } from '@/lib/api';
import { useFilters } from '@/state/filters';
import ExportDialog from '@/components/ui/ExportDialog';
import ActionDialog from '@/components/ui/ActionDialog';
import ToolSteps from '@/components/fx/ToolSteps';
import Glyph from '@/components/ui/Glyph';
import { CopyStateIcon, NewChatIcon, RetryIcon, SendStateIcon, SparkIcon, WorkIcon } from '@/components/ui/StateIcons';

// starters grouped by what the person wants to do; the last one shows the assistant saying what it cannot know
const STARTERS = [
  { t: 'Understand', g: 'zones', items: ['Why is Kasserine red?', 'Pourquoi Kasserine est rouge ?'] },
  { t: 'Decide', g: 'priorities', items: ['Which sites should we fix first in Monastir?', 'Compare Sfax and Sousse.'] },
  { t: 'Act', g: 'customers', items: ['How many silent sufferers do we have, and what are they worth?', 'Export high-value customers at churn risk in Sfax.'] },
  { t: 'Limits', g: 'trust', items: ['What exactly will churn be in January?'] },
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

// plain answer text: blank lines make paragraphs; runs of "- ", "• " or "1. " lines make a list, even under a lead line
const BULLET = /^\s*([-•*]|\d+[.)])\s+/;
function AnswerText({ text }) {
  const out = [];
  String(text || '').trim().split(/\n\s*\n/).forEach((block, i) => {
    let para = []; let items = [];
    const flush = (k) => {
      if (para.length) out.push(<p key={`${i}p${k}`}>{para.map((l, n) => <span key={n}>{n > 0 && <br />}{l}</span>)}</p>);
      if (items.length) out.push(<ul key={`${i}u${k}`}>{items.map((l, n) => <li key={n}>{l}</li>)}</ul>);
      para = []; items = [];
    };
    block.split('\n').forEach((line, k) => {
      if (BULLET.test(line)) { if (para.length) { const p0 = para; para = []; out.push(<p key={`${i}l${k}`}>{p0.map((l, n) => <span key={n}>{n > 0 && <br />}{l}</span>)}</p>); } items.push(line.replace(BULLET, '')); }
      else { if (items.length) flush(k); para.push(line); }
    });
    flush('end');
  });
  return out;
}

function CopyAnswer({ text }) {
  const [copied, setCopied] = useState(false);
  return (
    <button type="button" className="nv-ans-act" aria-label={copied ? 'Copied' : 'Copy the answer'} title={copied ? 'Copied' : 'Copy'}
      onClick={async () => { try { await navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 1400); } catch (e) { /* no clipboard */ } }}>
      <CopyStateIcon copied={copied} />
    </button>
  );
}

function RetryButton({ onRetry, disabled }) {
  const [turns, setTurns] = useState(0);
  return (
    <button type="button" className="nv-ans-act" aria-label="Ask again" title="Ask again" disabled={disabled}
      onClick={() => { setTurns((t) => t + 1); onRetry(); }}>
      <RetryIcon turns={turns} />
    </button>
  );
}

function Answer({ m, onApprove, onRetry, busy }) {
  const r = m.response;
  const tables = [...new Set((r.proof || []).map((p) => p.table).filter(Boolean))];
  if (m.error) {
    return (
      <article className="nv-turn">
        <div className="nv-ans-error" role="alert">
          <span className="icon">error</span>
          <div><b>The assistant did not answer</b><small>{m.error}</small></div>
          <button type="button" className="btn btn-sm btn-outline-secondary" onClick={onRetry} disabled={busy}>Try again</button>
        </div>
      </article>
    );
  }
  return (
    <article className="nv-turn">
      <ToolSteps trace={r.trace || []} proof={r.proof || []} names={TOOL_NAMES} />
      <div className="nv-ans"><AnswerText text={r.answer} /></div>
      {r.unsupported_numbers?.length > 0 && <div className="nv-msg-warn"><span className="icon">warning</span>Some figures were not found in the tool results: {r.unsupported_numbers.join(', ')}</div>}
      {m.applied?.length > 0 && <div className="nv-msg-moved"><span className="icon">near_me</span>{m.applied.join(' · ')}</div>}
      {r.pending_action && (
        <div className="nv-approve">
          <div className="nv-approve-head">
            <span className="icon">{r.pending_action.type === 'export' ? 'download' : 'add_task'}</span>
            <b>{r.pending_action.type === 'export' ? 'Export waiting for your approval' : 'Action waiting for your approval'}</b>
          </div>
          <p>{r.pending_action.type === 'export'
            ? `${r.pending_action.preview?.rows ?? '?'} customers previewed by the assistant. Nothing leaves until you approve.`
            : `${r.pending_action.preview?.fix} on ${r.pending_action.preview?.site}. It is created as "to validate" only after you approve.`}</p>
          <div className="nv-approve-foot"><button type="button" className="btn btn-sm btn-primary" onClick={() => onApprove(r.pending_action)}>Review and approve</button></div>
        </div>
      )}
      {tables.length > 0 && (
        <div className="nv-sources" aria-label="Tables behind this answer">
          <span>From</span>{tables.map((t) => <code key={t}>{t.replace(/^m_/, '')}</code>)}
        </div>
      )}
      <div className="nv-ans-foot">
        <CopyAnswer text={r.answer || ''} />
        <RetryButton onRetry={onRetry} disabled={busy} />
        <span className="nv-ans-meta">
          {r.recorded && <span className="nv-tag-rec" title="Replayed answer: the language model was not reachable">Recorded</span>}
          {[r.provider && r.provider.split(':')[0], r.written_by && (r.written_by === 'tool templates' ? 'worded by the tool' : 'worded by the model'), r.seconds != null && `${r.seconds} s`].filter(Boolean).join(' · ')}
        </span>
      </div>
    </article>
  );
}

function Working({ question }) {
  const [s, setS] = useState(0);
  useEffect(() => { const id = setInterval(() => setS((v) => v + 1), 1000); return () => clearInterval(id); }, []);
  return (
    <article className="nv-turn" role="status" aria-live="polite">
      <div className="nv-working">
        <WorkIcon />
        <span className="nv-shine" data-text="Reading the data">Reading the data</span>
        <time>{s} s</time>
      </div>
      <p className="nv-working-q">Choosing tools for “{question}”</p>
    </article>
  );
}

/** The agent drawer, present on every screen (workflow 8). */
export default function AgentDrawer() {
  const [open, setOpen] = useState(false);
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [cleared, setCleared] = useState(0);
  const [approve, setApprove] = useState(null);
  const [toast, setToast] = useState(null);
  const apply = useApplyActions();
  const { meta } = useFilters();
  const end = useRef(null);
  const input = useRef(null);

  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }); }, [msgs, busy]);
  useEffect(() => { if (open) setTimeout(() => input.current?.focus(), 200); }, [open]);
  // the composer grows with the question, up to five lines
  useEffect(() => { const el = input.current; if (!el) return; el.style.height = 'auto'; el.style.height = `${Math.min(el.scrollHeight, 132)}px`; }, [text, open]);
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
    if (q == null) setText('');
    setBusy(true);
    setMsgs((m) => [...m, { role: 'user', text: question }]);
    try {
      const r = await api.post('/agent/chat', { question });
      const applied = apply(r.ui_actions);
      setMsgs((m) => [...m, { role: 'agent', question, response: r, applied }]);
    } catch (e) {
      setMsgs((m) => [...m, { role: 'agent', question, error: e.message || 'No answer', response: {} }]);
    }
    setBusy(false);
    setSent(true); setTimeout(() => setSent(false), 900);
  };

  askRef.current = ask;
  const pending = busy ? msgs.filter((m) => m.role === 'user').at(-1)?.text : null;

  const exportFilters = (f) => {
    const { store, query } = translate(f || {}, meta);
    return { ...store, ...query, silent: query.silent ? true : undefined };
  };

  return (
    <>
      {!open && (
        <button type="button" className="nv-agent-fab" onClick={() => setOpen(true)} title="Ask NetVision (Ctrl+J)" aria-keyshortcuts="Control+J Meta+J">
          <span className="beam" aria-hidden="true" /><Glyph name="ask" size={21} /><span>Ask</span>
        </button>
      )}
      <div className={`nv-agent${open ? ' open' : ''}`} role="dialog" aria-label="Ask NetVision">
        <header>
          <span className={`nv-agent-mark${busy ? ' busy' : ''}`}><SparkIcon busy={busy} /></span>
          <div className="nv-agent-title"><b>Ask NetVision</b><small>{busy ? 'Reading the data…' : 'Answers from the data, with the tools it used'}</small></div>
          <div className="ms-auto d-flex align-items-center gap-1">
            {msgs.length > 0 && (
              <button type="button" className="nv-agent-iconbtn" aria-label="New conversation" title="New conversation" disabled={busy}
                onClick={() => { setMsgs([]); setCleared((c) => c + 1); input.current?.focus(); }}><NewChatIcon turns={cleared} /></button>
            )}
            <button type="button" className="nv-agent-iconbtn" aria-label="Close the assistant" title="Close (Esc)" onClick={() => setOpen(false)}>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18" /></svg>
            </button>
          </div>
        </header>
        <div className="nv-agent-body">
          {msgs.length === 0 && (
            <div className="nv-agent-empty">
              <span className="nv-agent-hello" aria-hidden="true"><Glyph name="ask" size={22} /></span>
              <h3>What do you want to know?</h3>
              <p>Ask in English or French. The assistant reads the data through tools, moves the map and filters for you, and prepares exports or actions that you approve.</p>
              <div className="nv-starters">
                {STARTERS.map((g) => (
                  <section key={g.t}>
                    <h4><Glyph name={g.g} size={14} />{g.t}</h4>
                    {g.items.map((s) => (
                      <button key={s} type="button" onClick={() => ask(s)}>
                        <span>{s}</span>
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12h13M13 6l6 6-6 6" /></svg>
                      </button>
                    ))}
                  </section>
                ))}
              </div>
            </div>
          )}
          {msgs.map((m, i) => (m.role === 'user'
            ? <div key={i} className="nv-q">{m.text}</div>
            : <Answer key={i} m={m} onApprove={setApprove} busy={busy} onRetry={() => ask(m.question)} />))}
          {busy && <Working question={pending} />}
          <div ref={end} />
        </div>
        <form className="nv-composer" onSubmit={(e) => { e.preventDefault(); ask(); }}>
          <textarea ref={input} rows={1} value={text} onChange={(e) => setText(e.target.value)} maxLength={400}
            placeholder={msgs.length ? 'Ask a follow-up…' : 'Ask about a zone, a site, a customer…'} aria-label="Your question"
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); ask(); } }} />
          <div className="nv-composer-bar">
            <span className="nv-composer-hint"><kbd className="nv-kbd">↵</kbd> send <kbd className="nv-kbd">⇧</kbd><kbd className="nv-kbd">↵</kbd> new line</span>
            {text.length > 300 && <span className="nv-composer-count">{text.length}/400</span>}
            <button type="submit" className={`nv-send${text.trim() && !busy ? ' ready' : ''}`} disabled={busy || !text.trim()}
              aria-label={busy ? 'Waiting for the answer' : 'Send'}>
              <SendStateIcon state={busy ? 'sending' : sent ? 'done' : 'idle'} />
            </button>
          </div>
        </form>
        <div className="nv-agent-foot">Complaint text never goes to the model. Nothing is exported or created without your approval.</div>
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
