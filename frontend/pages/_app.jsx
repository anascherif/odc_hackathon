import 'boosted/dist/css/boosted-grid.min.css';
import 'boosted/dist/css/boosted-utilities.min.css';
import '@/styles/app.css';
import { Chart as ChartJS } from 'chart.js';
import { FilterProvider } from '@/state/filters';

// One look for every chart: the UI font, muted ticks, hairline grids, a dark tooltip.
ChartJS.defaults.font.family = "'Inter', 'Helvetica Neue', 'Segoe UI', sans-serif";
ChartJS.defaults.font.size = 11;
ChartJS.defaults.color = '#858b97';
ChartJS.defaults.borderColor = 'rgba(255,255,255,.05)';
ChartJS.defaults.set('plugins.tooltip', {
  backgroundColor: 'rgba(20,22,27,.97)', borderColor: 'rgba(255,255,255,.12)', borderWidth: 1, padding: 10, cornerRadius: 8,
  titleColor: '#eceef2', bodyColor: '#b0b5bf', titleFont: { weight: '600' }, boxPadding: 4, usePointStyle: true,
});

export default function App({ Component, pageProps }) {
  return (
    <FilterProvider>
      <Component {...pageProps} />
    </FilterProvider>
  );
}
