import 'boosted/dist/css/boosted-grid.min.css';
import 'boosted/dist/css/boosted-utilities.min.css';
import '@/styles/app.css';
import { Chart as ChartJS } from 'chart.js';
import { useEffect } from 'react';
import { FilterProvider } from '@/state/filters';
import { Sidebar } from '@/components/layout/TopBar';

// One look for every chart: the UI font, muted ticks, hairline grids, a dark tooltip.
ChartJS.defaults.font.family = "'Inter', 'Helvetica Neue', 'Segoe UI', sans-serif";
ChartJS.defaults.font.size = 11;
ChartJS.defaults.color = '#858b97';
ChartJS.defaults.borderColor = 'rgba(255,255,255,.05)';
ChartJS.defaults.set('plugins.tooltip', {
  backgroundColor: 'rgba(20,22,27,.97)', borderColor: 'rgba(255,255,255,.12)', borderWidth: 1, padding: 10, cornerRadius: 8,
  titleColor: '#eceef2', bodyColor: '#b0b5bf', titleFont: { weight: '600' }, boxPadding: 4, usePointStyle: true,
});

// Surfaces that catch a soft light under the pointer: one listener for the whole app, CSS does the rest.
const LIT = '.nv-box, .nv-hero, .nv-stat, .nv-brief, .nv-tablebox, .nv-owner, .nv-list';
import AgentDrawer from '@/components/layout/AgentDrawer';

export default function App({ Component, pageProps }) {
  useEffect(() => {
    let raf = 0; let last = null;
    const move = (e) => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        const el = e.target.closest?.(LIT);
        if (last && last !== el) last.classList.remove('lit');
        last = el;
        if (!el) return;
        const r = el.getBoundingClientRect();
        el.style.setProperty('--mx', `${e.clientX - r.left}px`);
        el.style.setProperty('--my', `${e.clientY - r.top}px`);
        el.classList.add('lit');
      });
    };
    const leave = () => { last?.classList.remove('lit'); last = null; };
    window.addEventListener('pointermove', move, { passive: true });
    document.addEventListener('pointerleave', leave);
    return () => { window.removeEventListener('pointermove', move); document.removeEventListener('pointerleave', leave); cancelAnimationFrame(raf); };
  }, []);
  return (
    <FilterProvider>
      {/* the sidebar lives above the pages, so its marker can glide from one view to the next */}
      <Sidebar />
      <Component {...pageProps} />
      {/* outside the pages so the conversation survives the navigation the assistant triggers */}
      <AgentDrawer />
    </FilterProvider>
  );
}
