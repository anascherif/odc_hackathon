import Head from 'next/head'
import { useStore } from '../../state/store'
import { ErrorAlert, Loading } from '../common/States'
import AgentDrawer from './AgentDrawer'
import Breadcrumb from './Breadcrumb'
import FilterBar from './FilterBar'
import TopBar from './TopBar'

export default function AppLayout({ title, breadcrumb = true, side = null, children }) {
  const { state, actions } = useStore()
  return (
    <>
      <Head>
        <title>{title ? `${title} · NetVision` : 'NetVision'}</title>
      </Head>
      <TopBar />
      <FilterBar />
      {breadcrumb ? <Breadcrumb /> : null}
      <div className={`nv-body${side ? ' with-side' : ''}`}>
        <main className="nv-main" id="main">
          {state.metaError ? <ErrorAlert error={state.metaError} onRetry={actions.reloadMeta} /> : null}
          {!state.meta && !state.metaError ? <Loading lines={4} /> : children}
        </main>
        {side ? <aside className="nv-side">{side}</aside> : null}
      </div>
      <AgentDrawer />
    </>
  )
}
