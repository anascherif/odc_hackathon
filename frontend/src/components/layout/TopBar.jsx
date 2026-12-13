import Link from 'next/link'
import { useRouter } from 'next/router'
import { useStore } from '../../state/store'

export const TABS = [
  { href: '/', label: 'Executive' },
  { href: '/zones', label: 'Zones' },
  { href: '/customers', label: 'Customers' },
  { href: '/priorities', label: 'Priorities' },
  { href: '/irritants', label: 'Irritants' },
  { href: '/trust', label: 'Trust' },
]

export default function TopBar() {
  const router = useRouter()
  const { state, actions } = useStore()
  const mode = state.meta?.data_mode

  return (
    <header className="nv-topbar" role="banner">
      <Link href="/" className="nv-brand" aria-label="NetVision home">
        <span className="nv-brand-mark" aria-hidden="true" />
        <span>NetVision</span>
        <span className="nv-brand-sub">CX Pulse</span>
      </Link>
      <nav className="nv-tabs" aria-label="Screens">
        {TABS.map((t) => {
          const active = t.href === '/' ? router.pathname === '/' : router.pathname.startsWith(t.href)
          return (
            <Link key={t.href} href={t.href} className={`nv-tab${active ? ' active' : ''}`} aria-current={active ? 'page' : undefined}>
              {t.label}
            </Link>
          )
        })}
      </nav>
      <div className="nv-topbar-right">
        {mode === 'mock' ? <span className="nv-badge-mock" title="The app is not on real data">Mock data</span> : null}
        <form
          className="nv-search"
          role="search"
          onSubmit={(e) => {
            e.preventDefault()
            const q = new FormData(e.currentTarget).get('q')?.toString().trim()
            if (q) router.push({ pathname: '/customers', query: { q } })
          }}
        >
          <label htmlFor="nv-search-input" className="visually-hidden">Search site, governorate, delegation or customer reference</label>
          <input id="nv-search-input" name="q" className="form-control form-control-sm" placeholder="Search C-004821, site, zone…" autoComplete="off" />
        </form>
        <button type="button" className="btn btn-sm btn-primary" onClick={() => actions.toggleAgent()} aria-expanded={state.agentOpen}>
          Ask
        </button>
      </div>
    </header>
  )
}
