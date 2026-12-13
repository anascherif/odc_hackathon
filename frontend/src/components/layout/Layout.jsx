import Head from 'next/head';
import TopBar from './TopBar';
import FilterBar from './FilterBar';

/** Page shell: black top bar, filter bar, main area and an optional 440 px side panel. */
export default function Layout({ title, side, children }) {
  return (
    <>
      <Head><title>{title ? `${title} · NetVision` : 'NetVision'}</title></Head>
      <TopBar />
      <FilterBar />
      <div className="nv-body">
        <main className="nv-main">{children}</main>
        {side && <aside className="nv-side">{side}</aside>}
      </div>
    </>
  );
}
