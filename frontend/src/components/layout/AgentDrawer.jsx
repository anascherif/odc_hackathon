// Agent drawer (task F10): chat, tool trace, proof links, Approve for pending actions.
// The agent itself (POST /api/agent/chat, tasks B9-B10) belongs to the AI track; until it is
// mounted the drawer says so. ui_actions go through the same store functions as clicks.
import { useState } from 'react'
import { confirmExport } from '../actions/ActionDialog'
import { api } from '../../lib/api'
import { applyUiAction, useStore } from '../../state/store'

function Trace({ trace }) {
  if (!trace?.length) return null
  return (
    <details className="nv-trace">
      <summary>Trace ({trace.length} tool{trace.length > 1 ? 's' : ''})</summary>
      <ul>{trace.map((t, i) => <li key={i}><code>{t.tool}</code> {JSON.stringify(t.args)} · {t.rows ?? '—'} rows · {t.ms ?? '—'} ms</li>)}</ul>
    </details>
  )
}

function Pending({ pending, onDone }) {
  const [state, setState] = useState('open')
  const [msg, setMsg] = useState(null)
  if (!pending || state === 'cancelled') return null
  const approve = async () => {
    try {
      if (pending.type === 'export') setMsg(`${(await confirmExport(pending.token)).toLocaleString()} rows downloaded.`)
      else if (pending.type === 'view') { await api.post('/views/confirm', { token: pending.token }); setMsg('View saved.') }
      else { const a = await api.post('/actions/confirm', { token: pending.token }); setMsg(`Action #${a.id} created, status "to validate".`) }
      setState('done'); onDone?.()
    } catch (e) { setMsg(e.message) }
  }
  return (
    <div className="nv-pending">
      <div><strong>Pending {pending.type}</strong></div>
      <pre className="nv-sql">{JSON.stringify(pending.preview, null, 2)}</pre>
      {state === 'open' ? (
        <div className="d-flex gap-2"><button type="button" className="btn btn-sm btn-primary" onClick={approve}>Approve</button>
          <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => setState('cancelled')}>Cancel</button></div>
      ) : null}
      {msg ? <div className="nv-caption mt-1">{msg}</div> : null}
    </div>
  )
}

export default function AgentDrawer() {
  const { state, actions } = useStore()
  const [messages, setMessages] = useState([])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  if (!state.agentOpen) return null

  const send = async (e) => {
    e.preventDefault()
    const q = text.trim()
    if (!q) return
    setText('')
    setMessages((m) => [...m, { role: 'user', text: q }])
    setBusy(true)
    try {
      const r = await api.post('/agent/chat', { message: q, context: { scope: state.scope, filters: state.filters, selection: state.selection } })
      ;(r.ui_actions || []).forEach((ui) => applyUiAction(actions, ui))
      setMessages((m) => [...m, { role: 'agent', ...r }])
    } catch (err) {
      const unavailable = err.status === 404 || err.status === 405
      setMessages((m) => [...m, { role: 'agent', answer: unavailable ? 'The agent is not mounted on this backend yet (AI track, tasks B9–B10). Every figure is available on the screens.' : err.message, error: true }])
    } finally { setBusy(false) }
  }

  return (
    <aside className="nv-drawer" aria-label="Agent">
      <div className="nv-drawer-head">
        <strong>Ask NetVision</strong>
        <button type="button" className="btn-close" aria-label="Close" onClick={() => actions.toggleAgent(false)} />
      </div>
      <div className="nv-chat">
        {messages.length === 0 ? <p className="nv-caption">Try: "Why is Kasserine red?", "Export high-value customers at churn risk in Sfax", "Compare Sfax and Sousse".</p> : null}
        {messages.map((m, i) => (
          <div key={i} className={m.role === 'user' ? 'nv-msg-user' : `nv-msg-agent${m.error ? ' text-muted' : ''}`}>
            {m.role === 'user' ? m.text : (
              <>
                <div>{m.answer}{m.recorded ? <span className="nv-badge ms-1">recorded</span> : null}</div>
                <Trace trace={m.trace} />
                {m.proof?.length ? <div className="nv-caption">Proof: {m.proof.map((p) => `${p.metric} (${p.table}, ${p.formula})`).join('; ')}</div> : null}
                <Pending pending={m.pending_action} />
              </>
            )}
          </div>
        ))}
        {busy ? <div className="nv-caption">Thinking…</div> : null}
      </div>
      <form onSubmit={send} className="d-flex gap-1 mt-2">
        <input className="form-control form-control-sm" value={text} onChange={(e) => setText(e.target.value)} placeholder="Ask in English or French" aria-label="Question" />
        <button type="submit" className="btn btn-sm btn-primary" disabled={busy}>Send</button>
      </form>
    </aside>
  )
}
