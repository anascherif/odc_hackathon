import { Chart as ChartJS, LinearScale, PointElement, Tooltip } from 'chart.js';
import { Scatter } from 'react-chartjs-2';

ChartJS.register(LinearScale, PointElement, Tooltip);

const NAMES = {
  green_angry: 'Net fine · unhappy',
  red_angry: 'Net weak · unhappy',
  red_calm: 'Net weak · calm',
  green_calm: 'Net fine · calm',
};

/** Network score (x) against customer pain (y), one point per site, sized by impacted customers. */
export default function Quadrant({ data, onPoint }) {
  const { qos_green: xT, pain_angry: yT } = data.thresholds;
  const guides = {
    id: 'guides',
    afterDraw(chart) {
      const { ctx, chartArea: a, scales: { x, y } } = chart;
      ctx.save();
      ctx.strokeStyle = 'rgba(255,255,255,.22)'; ctx.setLineDash([2, 4]); ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(x.getPixelForValue(xT), a.top); ctx.lineTo(x.getPixelForValue(xT), a.bottom); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(a.left, y.getPixelForValue(yT)); ctx.lineTo(a.right, y.getPixelForValue(yT)); ctx.stroke();
      ctx.setLineDash([]); ctx.fillStyle = '#b0b5bf'; ctx.font = '500 12px "Inter", sans-serif';
      const c = data.counts;
      ctx.textAlign = 'left'; ctx.fillText(`${NAMES.red_angry} (${c.red_angry})`, a.left + 6, a.top + 14);
      ctx.fillText(`${NAMES.red_calm} (${c.red_calm})`, a.left + 6, a.bottom - 6);
      ctx.textAlign = 'right'; ctx.fillText(`${NAMES.green_angry} (${c.green_angry})`, a.right - 6, a.top + 14);
      ctx.fillText(`${NAMES.green_calm} (${c.green_calm})`, a.right - 6, a.bottom - 6);
      ctx.restore();
    },
  };
  const points = data.points.map((p) => ({ x: p.qos, y: p.pain, r: 2 + Math.sqrt(p.below_65) * 2, p }));
  return (
    <div style={{ height: 380 }}>
      <Scatter
        data={{ datasets: [{ data: points, pointRadius: points.map((p) => p.r), backgroundColor: points.map((p) => (p.p.quadrant === 'green_angry' ? 'rgba(255,121,0,.92)' : p.p.quadrant === 'red_angry' ? 'rgba(205,60,20,.8)' : 'rgba(176,181,191,.28)')), borderWidth: 1.5, borderColor: '#14161b' }] }}
        plugins={[guides]}
        options={{
          maintainAspectRatio: false,
          animation: false,
          scales: {
            x: { min: 0, max: 100, grid: { color: 'rgba(255,255,255,.05)' }, border: { display: false }, title: { display: true, color: '#b0b5bf', text: 'Network score of the site (QoS)' } },
            y: { min: 0, max: 100, grid: { color: 'rgba(255,255,255,.05)' }, border: { display: false }, title: { display: true, color: '#b0b5bf', text: 'Customer pain: % below 65' } },
          },
          plugins: { tooltip: { callbacks: { label: (c) => `${c.raw.p.site_code} (${c.raw.p.gouvernorat}): QoS ${c.raw.p.qos}, ${c.raw.p.below_65}/${c.raw.p.measured} below 65` } } },
          onClick: (_, els) => els[0] && onPoint?.(points[els[0].index].p),
        }}
      />
    </div>
  );
}
