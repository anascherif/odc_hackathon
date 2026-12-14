import { useEffect, useMemo, useRef } from 'react';
import { Chart as ChartJS, LinearScale, PointElement, Tooltip } from 'chart.js';
import { Scatter } from 'react-chartjs-2';
import { useTheme } from '@/state/theme';

ChartJS.register(LinearScale, PointElement, Tooltip);

export const QUADRANTS = {
  green_angry: 'Network fine · unhappy',
  red_angry: 'Weak network · unhappy',
  red_calm: 'Weak network · content',
  green_calm: 'Network fine · content',
};
// narrow plots: the same corners in fewer words
const TIGHT = { green_angry: 'Fine · unhappy', red_angry: 'Weak · unhappy', red_calm: 'Weak · content', green_calm: 'Fine · content' };
const FILL = { green_angry: [255, 121, 0, 0.92], red_angry: [205, 60, 20, 0.85], other: [176, 181, 191, 0.3] };
const rgba = ([r, g, b, a], k = 1) => `rgba(${r},${g},${b},${a * k})`;

/**
 * Network score (x) against customer pain (y), one point per site, sized by impacted customers.
 * hot: site lit from outside (a table row). onHover(site|null), onPoint(point), onRegion(quadrant|null).
 */
export default function Quadrant({ data, onPoint, hot, onHover, region, onRegion }) {
  const { c: th } = useTheme();
  const { qos_green: xT, pain_angry: yT } = data.thresholds;
  const chart = useRef(null);
  const points = useMemo(() => data.points.map((p) => ({ x: p.qos, y: p.pain, r: 2 + Math.sqrt(p.below_65) * 2, p })), [data]);
  // start the network axis just under the weakest site (never above the threshold) so the cloud uses the width
  const xMin = useMemo(() => {
    const lo = Math.min(xT, ...points.map((p) => p.x).filter((v) => v != null));
    return Math.max(0, Math.floor((lo - 5) / 10) * 10);
  }, [points, xT]);
  const state = useRef({ hot, region });
  state.current = { hot, region };

  const guides = useMemo(() => ({
    id: 'guides',
    beforeDatasetsDraw(c) {
      const { ctx, chartArea: a, scales: { x, y } } = c;
      const reg = state.current.region;
      if (!reg) return;
      const px = x.getPixelForValue(xT); const py = y.getPixelForValue(yT);
      const right = reg.startsWith('green'); const top = reg.endsWith('angry');
      ctx.save(); ctx.fillStyle = th.shade;
      ctx.fillRect(right ? px : a.left, top ? a.top : py, right ? a.right - px : px - a.left, top ? py - a.top : a.bottom - py);
      ctx.restore();
    },
    afterDraw(c) {
      const { ctx, chartArea: a, scales: { x, y } } = c;
      ctx.save();
      ctx.strokeStyle = th.faint; ctx.setLineDash([2, 4]); ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(x.getPixelForValue(xT), a.top); ctx.lineTo(x.getPixelForValue(xT), a.bottom); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(a.left, y.getPixelForValue(yT)); ctx.lineTo(a.right, y.getPixelForValue(yT)); ctx.stroke();
      ctx.setLineDash([]); ctx.font = '500 12px "Inter", sans-serif';
      const n = data.counts; const reg = state.current.region;
      const full = (q) => `${QUADRANTS[q]} (${n[q]})`;
      // a narrow plot drops the leading "Net" so the two top corners never collide
      const tight = ctx.measureText(full('red_angry')).width + ctx.measureText(full('green_angry')).width + 24 > a.right - a.left;
      const text = (q) => (tight ? `${TIGHT[q]} (${n[q]})` : full(q));
      const label = (q, align, px, py) => { ctx.fillStyle = !reg || reg === q ? th.label : th.labelOff; ctx.textAlign = align; ctx.fillText(text(q), px, py); };
      // top corners sit above the plot so dots at 100 % never run under them
      label('red_angry', 'left', a.left + 6, a.top - 12);
      label('red_calm', 'left', a.left + 6, a.bottom - 6);
      label('green_angry', 'right', a.right - 6, a.top - 12);
      label('green_calm', 'right', a.right - 6, a.bottom - 6);
      // ring the lit site so it reads at any size
      const lit = state.current.hot;
      const i = lit ? points.findIndex((p) => p.p.site_code === lit) : -1;
      if (i >= 0) {
        const el = c.getDatasetMeta(0).data[i];
        ctx.strokeStyle = '#fff'; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(el.x, el.y, points[i].r + 4, 0, Math.PI * 2); ctx.stroke();
      }
      ctx.restore();
    },
  }), [data, points, xT, yT, th]);

  // repaint without rebuilding the chart when the lit site or the region changes
  useEffect(() => { chart.current?.update('none'); }, [hot, region]);

  const colour = (ctx) => {
    const pt = points[ctx.dataIndex];
    if (!pt) return 'transparent';
    const base = FILL[pt.p.quadrant] || FILL.other;
    const { hot: h, region: reg } = state.current;
    const dim = (reg && pt.p.quadrant !== reg) || (h && pt.p.site_code !== h);
    return rgba(base, dim ? 0.35 : 1);
  };

  const quadrantAt = (c, evt) => {
    const { scales: { x, y }, chartArea: a } = c;
    if (evt.x < a.left || evt.x > a.right || evt.y < a.top || evt.y > a.bottom) return null;
    const green = x.getValueForPixel(evt.x) >= xT; const angry = y.getValueForPixel(evt.y) >= yT;
    return `${green ? 'green' : 'red'}_${angry ? 'angry' : 'calm'}`;
  };

  return (
    <div style={{ height: 380 }} onMouseLeave={() => onHover?.(null)}>
      <Scatter key={th.surface}
        ref={chart}
        data={{ datasets: [{ data: points, pointRadius: points.map((p) => p.r), pointHoverRadius: points.map((p) => p.r + 2), backgroundColor: colour, hoverBackgroundColor: colour, borderWidth: 1.5, borderColor: th.surface, hoverBorderColor: th.surface, clip: false }] }}
        plugins={[guides]}
        options={{
          maintainAspectRatio: false,
          animation: false,
          layout: { padding: { top: 30, right: 10 } },
          scales: {
            x: { min: xMin, max: 100, grid: { color: th.grid }, border: { display: false }, title: { display: true, color: th.title, text: 'Network score of the site' } },
            y: { min: 0, max: 100, grid: { color: th.grid }, border: { display: false }, title: { display: true, color: th.title, text: 'Unhappy customers on the site (%)' } },
          },
          plugins: { tooltip: { callbacks: { label: (c) => `${c.raw.p.site_code} (${c.raw.p.gouvernorat}): QoS ${c.raw.p.qos}, ${c.raw.p.below_65}/${c.raw.p.measured} below 65` } } },
          onHover: (evt, els, c) => {
            const p = els[0] && points[els[0].index].p;
            c.canvas.style.cursor = p || quadrantAt(c, evt) ? 'pointer' : 'default';
            onHover?.(p ? p.site_code : null);
          },
          // a point opens its site; empty space inside a quadrant keeps only that quadrant (click again to let go)
          onClick: (evt, els, c) => {
            if (els[0]) { onPoint?.(points[els[0].index].p); return; }
            const q = quadrantAt(c, evt);
            if (q) onRegion?.(region === q ? null : q);
          },
        }}
      />
    </div>
  );
}
