import { useState } from 'react';
import { BarElement, CategoryScale, Chart as ChartJS, LinearScale, Tooltip } from 'chart.js';
import { Bar } from 'react-chartjs-2';
import { useTheme } from '@/state/theme';

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip);

// technical contacts are the ones the network can fix: they take the accent; the other families stay neutral steps
export const FAMILY_COLOURS = { technical: '#ff7900', commercial: '#a3abbd', termination: '#6b7385', billing: '#d5d9e1', unclassified: '#3f444d', other: '#8a909c' };
// on white the neutral steps run the other way: darker greys carry, the palest would vanish
const FAMILY_COLOURS_LIGHT = { technical: '#ff7900', commercial: '#5b6272', termination: '#9aa1ae', billing: '#3d424c', unclassified: '#d3d7de', other: '#7a8190' };
export const familyColours = (theme) => (theme === 'light' ? FAMILY_COLOURS_LIGHT : FAMILY_COLOURS);
const NAMES = { technical: 'Technical', commercial: 'Commercial', termination: 'Termination', billing: 'Billing', unclassified: 'Not classified yet', other: 'Other' };

/**
 * Contacts per month, stacked by family.
 * focus: one family stays lit and the others fade. The legend hides or shows a family.
 */
export default function MonthlyBars({ rows, focus, onFocus }) {
  const { theme, c } = useTheme();
  const COLOURS = familyColours(theme);
  const FADED = c.track; // the families not followed step back to one neutral, not a muddy tint
  const [hidden, setHidden] = useState(() => new Set());
  const months = [...new Set(rows.map((r) => r.month))].sort();
  const order = Object.keys(COLOURS);
  const families = [...new Set(rows.map((r) => r.family))].sort((a, b) => order.indexOf(a) - order.indexOf(b));
  const label = (m) => new Date(`${m}-01`).toLocaleDateString('en-GB', { month: 'short' });
  const shown = families.filter((f) => !hidden.has(f));
  const toggle = (f) => setHidden((h) => {
    const n = new Set(h);
    if (n.has(f)) n.delete(f); else if (shown.length > 1) n.add(f); // never hide the last one
    return n;
  });
  const per = (f) => months.map((m) => rows.find((r) => r.month === m && r.family === f)?.n || 0);
  // the focused family sits on the baseline, so its shape can be read against a straight axis
  const stack = focus && shown.includes(focus) ? [focus, ...shown.filter((f) => f !== focus)] : shown;
  const series = focus ? per(focus) : null;
  const peak = series && series.indexOf(Math.max(...series));

  return (
    <div>
      <div style={{ height: 240 }}>
        <Bar
          data={{
            labels: months.map(label),
            datasets: stack.map((f) => {
              const col = COLOURS[f] || '#888';
              return {
                label: NAMES[f] || f,
                data: per(f),
                backgroundColor: focus && f !== focus ? FADED : col,
                borderRadius: 2, borderSkipped: false, maxBarThickness: 34, borderColor: c.surface, borderWidth: { top: 2 },
              };
            }),
          }}
          options={{
            maintainAspectRatio: false,
            animation: { duration: 260 },
            plugins: { legend: { display: false }, tooltip: { mode: 'index', intersect: false } },
            onClick: (_, els, c) => { const f = els[0] && stack[els[0].datasetIndex]; if (f && onFocus) onFocus(focus === f ? null : f); c.canvas.style.cursor = 'pointer'; },
            onHover: (_, els, c) => { c.canvas.style.cursor = els.length && onFocus ? 'pointer' : 'default'; },
            scales: {
              x: { stacked: true, grid: { display: false }, border: { display: false } },
              y: { stacked: true, beginAtZero: true, grid: { color: c.grid }, border: { display: false }, ticks: { precision: 0 } },
            },
          }}
        />
      </div>
      <div className="nv-legend mt-2">
        {families.map((f) => (
          <button key={f} type="button" className={`nv-legend-btn${hidden.has(f) ? ' off' : ''}`} aria-pressed={!hidden.has(f)} onClick={() => toggle(f)} title={hidden.has(f) ? 'Show' : 'Hide'}>
            <span className="nv-dot" style={{ background: COLOURS[f] }} />{NAMES[f] || f}
          </button>
        ))}
        <span className="caption ms-auto">
          {focus && series ? <><strong>{NAMES[focus]}</strong>: {series.reduce((s, v) => s + v, 0).toLocaleString('en-US')} contacts, peak in {label(months[peak])}. </> : null}
          The last month may still be running.
        </span>
      </div>
    </div>
  );
}
