// Agent drawer shell. The chat, trace, proof links and Approve button arrive in task F10,
// against POST /api/agent/chat (built by the AI and data track, tasks B9 and B10).
import { useStore } from '../../state/store'

export default function AgentDrawer() {
  const { state, actions } = useStore()
  if (!state.agentOpen) return null
  return (
    <aside className="nv-drawer" aria-label="Agent">
      <div className="nv-drawer-head">
        <h2 className="nv-panel-title mb-0">Ask NetVision</h2>
        <button type="button" className="btn-close" aria-label="Close" onClick={() => actions.toggleAgent(false)} />
      </div>
      <p className="nv-caption">The agent explains scores, moves the map and prepares actions. Every figure comes from a tool result; every action waits for your approval.</p>
    </aside>
  )
}
