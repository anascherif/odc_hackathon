import Head from 'next/head';
import TopBar, { Sidebar } from './TopBar';
import FilterBar from './FilterBar';
import CommandPalette from './CommandPalette';

/** Shell: icon sidebar, header, filter pills, main area and an optional side panel. */
export default function Layout({ title, side, filters = true, children }) {
  return (
    <>
      <Head><title>{title ? `${title} · NetVision` : 'NetVision'}</title></Head>
      <Sidebar />
      <TopBar title={title} />
      {filters && <FilterBar />}
      <div className="nv-body">
        <main className="nv-main">{children}</main>
        {side && <aside className="nv-side">{side}</aside>}
      </div>
      <CommandPalette />
    </>
  );
}
