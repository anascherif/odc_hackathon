import Link from 'next/link';
import { useRouter } from 'next/router';
import { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion, useMotionValue, useReducedMotion, useSpring, useTransform } from 'motion/react';
import { useFilters } from '@/state/filters';
import { useTheme } from '@/state/theme';
import Glyph, { Mark } from '@/components/ui/Glyph';

export const TABS = [
  ['/', 'Executive', 'executive'],
  ['/zones', 'Zones', 'zones'],
  ['/customers', 'Customers', 'customers'],
  ['/priorities', 'Priorities', 'priorities'],
  ['/irritants', 'Irritants', 'irritants'],
  ['/trust', 'Trust', 'trust'],
];

// one icon in the dock: grows with the pointer's distance (macOS-style), names itself on hover or focus
function DockItem({ mouseY, href, label, icon, active, still }) {
  const ref = useRef(null);
  const [tip, setTip] = useState(false);
  const dist = useTransform(mouseY, (y) => {
    const b = ref.current?.getBoundingClientRect();
    return b && Number.isFinite(y) ? y - (b.top + b.height / 2) : 999;
  });
  const grow = useTransform(dist, [-96, 0, 96], [1, still ? 1 : 1.34, 1]);
  const scale = useSpring(grow, { stiffness: 420, damping: 30, mass: 0.35 });
  const lift = useTransform(scale, [1, 1.34], [0, still ? 0 : 3]);
  return (
    <Link ref={ref} href={href} className={`nv-dock-it${active ? ' active' : ''}`} aria-label={label} aria-current={active ? 'page' : undefined}
      onMouseEnter={() => setTip(true)} onMouseLeave={() => setTip(false)} onFocus={() => setTip(true)} onBlur={() => setTip(false)}>
      <motion.span className="nv-dock-ic" style={{ scale, x: lift }} whileTap={{ scale: 0.86 }}><Glyph name={icon} size={22} /></motion.span>
      {active && <motion.span layoutId="dock-dot" className="nv-dock-dot" transition={{ type: 'spring', stiffness: 520, damping: 34 }} />}
      <AnimatePresence>
        {tip && (
          <motion.span className="nv-dock-tip" aria-hidden="true" initial={{ opacity: 0, x: -6, scale: 0.96 }} animate={{ opacity: 1, x: 0, scale: 1 }}
            exit={{ opacity: 0, x: -4, transition: { duration: 0.12 } }} transition={{ type: 'spring', stiffness: 600, damping: 32 }}>{label}</motion.span>
        )}
      </AnimatePresence>
    </Link>
  );
}

export function Sidebar() {
  const router = useRouter();
  const { meta } = useFilters();
  const down = meta?.error;
  const mouseY = useMotionValue(Infinity);
  const still = useReducedMotion();
  return (
    <aside className="nv-sidebar">
      <Link href="/" className="nv-logo" aria-label="NetVision home" title="NetVision CX Pulse"><Mark /></Link>
      <nav className="nv-dock" aria-label="Views" onMouseMove={(e) => mouseY.set(e.clientY)} onMouseLeave={() => mouseY.set(Infinity)}>
        {TABS.map(([href, label, icon]) => (
          <DockItem key={href} mouseY={mouseY} href={href} label={label} icon={icon} active={router.pathname === href} still={still} />
        ))}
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
