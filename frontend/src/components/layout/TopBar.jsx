import Link from 'next/link';
import { useRouter } from 'next/router';
import { useState } from 'react';
import { useFilters } from '@/state/filters';

const TABS = [
  ['/', 'Executive'], ['/zones', 'Zones'], ['/customers', 'Customers'],
  ['/priorities', 'Priorities'], ['/irritants', 'Irritants'], ['/trust', 'Trust'],
];

export default function TopBar() {
  const router = useRouter();
  const { meta } = useFilters();
  const [q, setQ] = useState('');
  const go = (e) => {
    e.preventDefault();
    const ref = q.trim().toUpperCase();
    if (!ref) return;
    router.push(/^C-\d+$/.test(ref) ? `/customers?ref=${ref}` : `/customers?q=${encodeURIComponent(q.trim())}`);
  };
  return (
    <header className="nv-top">
      <Link href="/" className="nv-brand"><span className="nv-logo" aria-hidden="true" />NetVision <span className="fw-normal">CX Pulse</span></Link>
      <nav className="nv-tabs" aria-label="Views">
        {TABS.map(([href, label]) => (
          <Link key={href} href={href} className={`nv-tab${router.pathname === href ? ' active' : ''}`}>{label}</Link>
        ))}
      </nav>
      <div className="nv-right">
        {meta && meta.data_mode !== 'real' && <span className="nv-badge-mock" title="Figures come from generated data with the real schema">Mock data</span>}
        {meta?.error && <span className="nv-badge-mock" style={{ borderColor: '#cd3c14', color: '#ff8a6b' }}>API unreachable</span>}
        <form onSubmit={go} role="search">
          <input className="nv-search" placeholder="Customer ref, e.g. C-000183" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search a customer" />
        </form>
      </div>
    </header>
  );
}
