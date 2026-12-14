import Head from 'next/head';
import TopBar from './TopBar';
import FilterBar from './FilterBar';
import CommandPalette from './CommandPalette';

/** Shell: icon sidebar, header, filter pills, main area and an optional side panel. */
export default function Layout({ title, side, filters = true, mainClass = '', children }) {
  return (
    <>
      <Head><title>{title ? `${title} · NetVision` : 'NetVision'}</title></Head>
      <TopBar title={title} />
      {filters && <FilterBar />}
      <div className="nv-body">
        <main className={`nv-main${mainClass ? ` ${mainClass}` : ''}`}>{children}</main>
        {side && <aside className="nv-side">{side}</aside>}
      </div>
      <CommandPalette />
    </>
  );
}
