import { BarElement, CategoryScale, Chart as ChartJS, LinearScale, Tooltip } from 'chart.js';
import { Bar } from 'react-chartjs-2';

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip);

// technical contacts are the ones the network can fix: they take the accent; the other families stay neutral steps
const COLOURS = { technical: '#ff7900', commercial: '#a3abbd', termination: '#6b7385', billing: '#d5d9e1' };
const NAMES = { technical: 'Technical', commercial: 'Commercial', termination: 'Termination', billing: 'Billing' };

/** Contacts per month, stacked by family. */
export default function MonthlyBars({ rows }) {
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
            backgroundColor: COLOURS[f] || '#888', borderRadius: 2, borderSkipped: false, maxBarThickness: 34, borderColor: '#14161b', borderWidth: { top: 2 },
          })),
        }}
        options={{
          maintainAspectRatio: false,
          plugins: { legend: { display: false }, tooltip: { mode: 'index', intersect: false } },
          scales: {
            x: { stacked: true, grid: { display: false }, border: { display: false } },
            y: { stacked: true, beginAtZero: true, grid: { color: 'rgba(255,255,255,.05)' }, border: { display: false }, ticks: { precision: 0 } },
          },
        }}
      />
      </div>
      <div className="nv-legend mt-2">{families.map((f) => <span key={f}><span className="nv-dot" style={{ background: COLOURS[f] }} />{NAMES[f] || f}</span>)}<span className="caption ms-auto">The last month may still be running.</span></div>
    </div>
  );
}
