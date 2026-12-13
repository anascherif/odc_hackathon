// One store for scope, filters, period and selection (architecture.md section 7).
// The agent's ui_actions and the user's clicks go through the same action creators.

import { createContext, useCallback, useContext, useEffect, useMemo, useReducer } from 'react'
import { api } from '../lib/api'

export const LEVELS = ['national', 'governorate', 'delegation', 'site', 'customer']

const initialState = {
  meta: null,
  metaError: null,
  // Breadcrumb path: [{ level: 'national', id: 'TN', name: 'Tunisia' }, ...]
  scope: [{ level: 'national', id: 'TN', name: 'Tunisia' }],
  filters: { periodType: 'month', period: null, product: 'all', offer: 'all', segment: 'all', usage: 'all', gov: 'all' },
  layer: 'qoe',
  selection: null, // { type: 'zone'|'site'|'customer', id, level }
  agentOpen: false,
}

function reducer(state, action) {
  switch (action.type) {
    case 'meta/loaded': {
      const p = action.meta.periods
      const filters = state.filters.period ? state.filters : { ...state.filters, periodType: p.default_type, period: p.default }
      return { ...state, meta: action.meta, metaError: null, filters }
    }
    case 'meta/error':
      return { ...state, metaError: action.error }
    case 'filters/set': {
      const next = { ...state.filters, ...action.patch }
      // A new period type needs a period of that type.
      if (action.patch.periodType && !action.patch.period && state.meta) {
        const list = state.meta.periods[action.patch.periodType] || []
        next.period = list[list.length - 1] || null
      }
      if (action.patch.product && action.patch.product !== state.filters.product) next.offer = 'all'
      return { ...state, filters: next }
    }
    case 'filters/reset':
      return { ...state, filters: { ...initialState.filters, periodType: state.meta?.periods.default_type || 'month', period: state.meta?.periods.default || null } }
    case 'scope/drill': {
      const depth = LEVELS.indexOf(action.item.level)
      const kept = state.scope.filter((s) => LEVELS.indexOf(s.level) < depth)
      return { ...state, scope: [...kept, action.item], selection: { type: action.item.level === 'customer' ? 'customer' : action.item.level === 'site' ? 'site' : 'zone', id: action.item.id, level: action.item.level } }
    }
    case 'scope/back': {
      const scope = state.scope.slice(0, action.index + 1)
      const last = scope[scope.length - 1]
      return { ...state, scope, selection: last.level === 'national' ? null : { type: 'zone', id: last.id, level: last.level } }
    }
    case 'scope/set':
      return { ...state, scope: action.scope }
    case 'layer/set':
      return { ...state, layer: action.layer }
    case 'selection/set':
      return { ...state, selection: action.selection }
    case 'agent/toggle':
      return { ...state, agentOpen: action.open ?? !state.agentOpen }
    default:
      return state
  }
}

const StoreContext = createContext(null)

export function StoreProvider({ children }) {
  const [state, dispatch] = useReducer(reducer, initialState)

  const loadMeta = useCallback(async () => {
    try {
      dispatch({ type: 'meta/loaded', meta: await api.get('/meta') })
    } catch (error) {
      dispatch({ type: 'meta/error', error })
    }
  }, [])

  useEffect(() => { loadMeta() }, [loadMeta])

  const actions = useMemo(() => ({
    reloadMeta: loadMeta,
    setFilters: (patch) => dispatch({ type: 'filters/set', patch }),
    resetFilters: () => dispatch({ type: 'filters/reset' }),
    drill: (item) => dispatch({ type: 'scope/drill', item }),
    back: (index) => dispatch({ type: 'scope/back', index }),
    setScope: (scope) => dispatch({ type: 'scope/set', scope }),
    setLayer: (layer) => dispatch({ type: 'layer/set', layer }),
    select: (selection) => dispatch({ type: 'selection/set', selection }),
    toggleAgent: (open) => dispatch({ type: 'agent/toggle', open }),
  }), [loadMeta])

  const value = useMemo(() => ({ state, actions }), [state, actions])
  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>
}

export function useStore() {
  const ctx = useContext(StoreContext)
  if (!ctx) throw new Error('useStore must be used inside StoreProvider')
  return ctx
}

// Apply one agent ui_action through the same functions as a click (task F10).
export function applyUiAction(actions, ui) {
  switch (ui.type) {
    case 'map_navigate':
      return actions.drill({ level: ui.level, id: ui.id, name: ui.name || ui.id })
    case 'set_filters':
      return actions.setFilters(ui.filters || {})
    case 'open_panel':
      return actions.select({ type: ui.panel, id: ui.id, level: ui.level })
    default:
      return undefined
  }
}
