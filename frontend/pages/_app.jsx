import 'boosted/dist/css/boosted-grid.min.css';
import 'boosted/dist/css/boosted-utilities.min.css';
import '@/styles/app.css';
import '@/styles/overview.css';
import '@/styles/skeleton.css';
import '@/styles/crm.css';
import { Chart as ChartJS } from 'chart.js';
import { useEffect } from 'react';
import { FilterProvider } from '@/state/filters';
import { Sidebar } from '@/components/layout/TopBar';

import { ThemeProvider, useTheme } from '@/state/theme';

// One look for every chart: the UI font, muted ticks, hairline grids, a tooltip on the page's own surface.
ChartJS.defaults.font.family = "'Inter', 'Helvetica Neue', 'Segoe UI', sans-serif";
ChartJS.defaults.font.size = 11;
ChartJS.defaults.set('plugins.tooltip', { borderWidth: 1, padding: 10, cornerRadius: 8, titleFont: { weight: '600' }, boxPadding: 4, usePointStyle: true });

/** Theme colours into Chart.js defaults. Set during render (not in an effect) so charts below build with them. */
function ChartTheme({ children }) {
  const { c } = useTheme();
  ChartJS.defaults.color = c.tick;
  ChartJS.defaults.borderColor = c.grid;
  Object.assign(ChartJS.defaults.plugins.tooltip, { backgroundColor: c.tipBg, borderColor: c.tipBorder, titleColor: c.tipText, bodyColor: c.tipSub });
  return children;
}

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
    <ThemeProvider>
      <ChartTheme>
        <FilterProvider>
          {/* the sidebar lives above the pages, so its marker can glide from one view to the next */}
          <Sidebar />
          <Component {...pageProps} />
          {/* outside the pages so the conversation survives the navigation the assistant triggers */}
          <AgentDrawer />
        </FilterProvider>
      </ChartTheme>
    </ThemeProvider>
  );
}
