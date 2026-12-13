import { useStore } from '../../state/store'

export default function Breadcrumb() {
  const { state, actions } = useStore()
  const { scope } = state
  return (
    <nav aria-label="breadcrumb" className="nv-breadcrumb">
      <ol className="breadcrumb mb-0">
        {scope.map((s, i) => {
          const last = i === scope.length - 1
          return (
            <li key={`${s.level}:${s.id}`} className={`breadcrumb-item${last ? ' active' : ''}`} aria-current={last ? 'page' : undefined}>
              {last ? s.name : <button type="button" className="btn btn-link p-0 nv-crumb" onClick={() => actions.back(i)}>{s.name}</button>}
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
