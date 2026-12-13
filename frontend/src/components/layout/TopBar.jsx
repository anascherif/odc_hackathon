import Link from 'next/link';
import { useRouter } from 'next/router';
import { useEffect, useRef, useState } from 'react';
import { useFilters } from '@/state/filters';

export const TABS = [
  ['/', 'Executive', 'space_dashboard'],
  ['/zones', 'Zones', 'map'],
  ['/customers', 'Customers', 'groups'],
  ['/priorities', 'Priorities', 'bolt'],
  ['/irritants', 'Irritants', 'forum'],
  ['/trust', 'Trust', 'verified'],
];

export function Sidebar() {
  const router = useRouter();
  const { meta } = useFilters();
  const down = meta?.error;
  return (
    <aside className="nv-sidebar">
      <Link href="/" className="nv-logo" aria-label="NetVision home" title="NetVision CX Pulse"><span className="icon">radar</span></Link>
      <nav className="nv-nav" aria-label="Views">
        {TABS.map(([href, label, icon]) => (
          <Link key={href} href={href} className={router.pathname === href ? 'active' : ''}>
            <span className="icon">{icon}</span>{label}
          </Link>
        ))}
      </nav>
      {meta && <div className="nv-side-foot" title={down ? 'The API does not answer' : 'The API answers'}><span className="nv-pulse" style={down ? { background: 'var(--bad)' } : null} />{down ? 'Offline' : 'Online'}</div>}
    </aside>
  );
}

export default function TopBar({ title }) {
  const router = useRouter();
  const { meta } = useFilters();
  const [q, setQ] = useState('');
  const input = useRef(null);
  // "/" jumps to the search box from anywhere, like most product tools
  useEffect(() => {
    const onKey = (e) => {
      if (e.key !== '/' || e.metaKey || e.ctrlKey || /input|textarea|select/i.test(e.target.tagName)) return;
      e.preventDefault(); input.current?.focus();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);
  const go = (e) => {
    e.preventDefault();
    const ref = q.trim().toUpperCase();
    if (!ref) return;
    router.push(/^C-\d+$/.test(ref) ? `/customers?ref=${ref}` : `/customers?q=${encodeURIComponent(q.trim())}&below=0`);
  };
  return (
    <header className="nv-header">
      <div className="nv-title">
        <span className="eyebrow">CX Pulse</span>
        <span className="name">{title}</span>
      </div>
      <div className="grow" />
      {meta && !meta.error && meta.data_mode !== 'real' && <span className="nv-mock" title="Generated data with the real schema">Mock data</span>}
      {meta?.error && <span className="nv-mock err">API unreachable</span>}
      <form onSubmit={go} role="search" className="nv-search">
        <span className="icon">search</span>
        <input ref={input} placeholder="Customer C-000183 or a site" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search a customer or site" />
        <kbd className="nv-kbd">/</kbd>
      </form>
    </header>
  );
}
