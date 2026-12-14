import Link from 'next/link';
import { useRouter } from 'next/router';
import { useEffect, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import { useFilters } from '@/state/filters';
import { useTheme } from '@/state/theme';
import Glyph from '@/components/ui/Glyph';
import LogoMark from '@/components/ui/LogoMark';

export const TABS = [
  ['/', 'Executive', 'executive'],
  ['/zones', 'Zones', 'zones'],
  ['/customers', 'Customers', 'customers'],
  ['/priorities', 'Priorities', 'priorities'],
  ['/irritants', 'Irritants', 'irritants'],
  ['/trust', 'Trust', 'trust'],
];

// one icon in the dock: a quiet hover plate and its name beside it; the current view keeps an orange dot
function DockItem({ href, label, icon, active }) {
  const [tip, setTip] = useState(false);
  return (
    <Link href={href} className={`nv-dock-it${active ? ' active' : ''}`} aria-label={label} aria-current={active ? 'page' : undefined}
      onMouseEnter={() => setTip(true)} onMouseLeave={() => setTip(false)} onFocus={() => setTip(true)} onBlur={() => setTip(false)}>
      <Glyph name={icon} size={21} />
      {active && <motion.span layoutId="dock-dot" className="nv-dock-dot" transition={{ type: 'spring', stiffness: 520, damping: 40 }} />}
      <AnimatePresence>
        {tip && (
          <motion.span className="nv-dock-tip" aria-hidden="true" initial={{ opacity: 0, x: -3 }} animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, transition: { duration: 0.08 } }} transition={{ duration: 0.12, ease: 'easeOut' }}>{label}</motion.span>
        )}
      </AnimatePresence>
    </Link>
  );
}

export function Sidebar() {
  const router = useRouter();
  const { meta } = useFilters();
  const down = meta?.error;
  return (
    <aside className="nv-sidebar">
      <Link href="/" className="nv-logo" aria-label="NetVision home" title="NetVision CX Pulse"><LogoMark /></Link>
      <nav className="nv-dock" aria-label="Views">
        {TABS.map(([href, label, icon]) => <DockItem key={href} href={href} label={label} icon={icon} active={router.pathname === href} />)}
      </nav>
      {meta && <div className="nv-side-foot" title={down ? 'The API does not answer' : 'The API answers'}><span className="nv-pulse" style={down ? { background: 'var(--bad)' } : null} />{down ? 'Offline' : 'Online'}</div>}
    </aside>
  );
}

export default function TopBar({ title }) {
  const { meta } = useFilters();
  const [mac, setMac] = useState(false);
  useEffect(() => { setMac(/Mac|iPhone|iPad/.test(navigator.platform)); }, []);
  const open = () => window.dispatchEvent(new CustomEvent('nv:palette'));
  return (
    <header className="nv-header">
      <div className="nv-title">
        <span className="eyebrow">CX Pulse</span>
        <span className="name">{title}</span>
      </div>
      <div className="grow" />
      {meta && !meta.error && meta.data_mode !== 'real' && <span className="nv-mock" title="Generated data with the real schema">Mock data</span>}
      {meta?.error && <span className="nv-mock err">API unreachable</span>}
      <button type="button" className="nv-search" onClick={open} aria-label="Search customers, sites and views" aria-keyshortcuts="Control+K Meta+K /">
        <span className="icon">search</span>
        <span className="ph">Customer, MSI token, site…</span>
        <kbd className="nv-kbd">{mac ? '⌘' : 'Ctrl'} K</kbd>
      </button>
      <ThemeButton />
    </header>
  );
}

function ThemeButton() {
  const { theme, toggle } = useTheme();
  const next = theme === 'light' ? 'dark' : 'light';
  return (
    <button type="button" className="nv-theme-btn" onClick={toggle} title={`Switch to the ${next} theme`} aria-label={`Switch to the ${next} theme`}>
      <span className="icon" style={{ fontSize: 18 }}>{theme === 'light' ? 'dark_mode' : 'light_mode'}</span>
    </button>
  );
}
