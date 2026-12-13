import { BarElement, CategoryScale, Chart as ChartJS, LinearScale, Tooltip } from 'chart.js';
import { Bar } from 'react-chartjs-2';
import { useTheme } from '@/state/theme';

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip);

const COLOURS = { technical: '#ff7900', commercial: '#4fc3f7', termination: '#ef5350', billing: '#b39ddb', unclassified: '#5a5a5a', other: '#8d6e63' };
const NAMES = { technical: 'Technical', commercial: 'Commercial', termination: 'Termination', billing: 'Billing', unclassified: 'Not classified yet', other: 'Other' };

/** Contacts per month, stacked by family. */
export default function MonthlyBars({ rows }) {
  const { c } = useTheme();
  const months = [...new Set(rows.map((r) => r.month))].sort();
  const families = [...new Set(rows.map((r) => r.family))].sort((a, b) => Object.keys(COLOURS).indexOf(a) - Object.keys(COLOURS).indexOf(b));
  const label = (m) => new Date(`${m}-01`).toLocaleDateString('en-GB', { month: 'short' });
  return (
    <div>
      <div style={{ height: 230 }}>
      <Bar
        data={{
          labels: months.map(label),
          datasets: families.map((f) => ({
            label: NAMES[f] || f,
            data: months.map((m) => rows.find((r) => r.month === m && r.family === f)?.n || 0),
            backgroundColor: COLOURS[f] || '#888', borderRadius: 3, borderSkipped: false, maxBarThickness: 38,
          })),
        }}
        options={{
          maintainAspectRatio: false,
          plugins: { legend: { display: false }, tooltip: { mode: 'index', intersect: false } },
          scales: {
            x: { stacked: true, grid: { display: false }, ticks: { color: c.tick } },
            y: { stacked: true, beginAtZero: true, grid: { color: c.grid }, ticks: { color: c.tick, precision: 0 } },
          },
        }}
      />
      </div>
      <div className="nv-legend mt-2">{families.map((f) => <span key={f}><span className="nv-dot" style={{ background: COLOURS[f] }} />{NAMES[f] || f}</span>)}<span className="caption ms-auto">The last month may still be running.</span></div>
    </div>
  );
}
