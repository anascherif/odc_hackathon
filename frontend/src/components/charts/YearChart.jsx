import { useMemo } from 'react';
import { Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useTheme } from '@/state/theme';

/**
 * The year, week by week, drawn the castvalue way (Recharts): dashed horizontal grid, lines that draw in,
 * and a tooltip card that glides from week to week. The forecast continues the line dashed, with its P10–P90 band.
 * rows: [{ week, mean_score, share_below_65, event }], forecast: [{ week, p10, p50, p90 }]
 */
const ORANGE = '#ff7900';
const FC = '#7c5cff';
const day = (w) => new Date(`${w}T00:00:00`);
const short = (w) => day(w).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
const month = (w) => day(w).toLocaleDateString('en-GB', { month: 'short' });

function Tip({ active, payload, labels, color = ORANGE, period = 'week', unit = '/100' }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  const rows = [];
  if (p.score != null) rows.push([labels?.score || 'Score', `${p.score.toFixed(1)}${unit}`, color]);
  if (p.share != null) rows.push([labels?.share || 'Below 65', `${p.share.toFixed(1)} %`, '#ef5350']);
  if (p.fc != null && p.score == null) rows.push(['Forecast', `${p.fc.toFixed(1)}/100`, FC]);
  if (p.band && p.score == null) rows.push(['Range', `${p.band[0].toFixed(1)} – ${p.band[1].toFixed(1)}`, FC]);
  return (
    <div className="dashboard-chart-tooltip">
      <strong>{period === 'month' ? day(p.week).toLocaleDateString('en-GB', { month: 'long', year: 'numeric' }) : `Week of ${short(p.week)}`}</strong>
      {rows.map(([n, v, c]) => <span key={n} style={{ color: c }}><i style={{ backgroundColor: c }} />{n} <b>{v}</b></span>)}
      {p.event && <em>{p.event}</em>}
    </div>
  );
}

export default function YearChart({ rows, forecast, labels, height = 320, color = ORANGE, period = 'week', unit = '/100' }) {
  const { c } = useTheme();
  const data = useMemo(() => {
    const out = rows.map((r) => ({ week: r.week, score: r.mean_score, share: r.share_below_65, event: r.event }));
    const last = out[out.length - 1];
    (forecast || []).forEach((f) => {
      const same = out.find((r) => r.week === f.week);
      if (same) Object.assign(same, { fc: f.p50, band: [f.p10, f.p90] });
      else out.push({ week: f.week, fc: f.p50, band: [f.p10, f.p90] });
    });
    // the dashed forecast starts on the last measured week, so the two lines join
    if (last && last.score != null) Object.assign(last, { fc: last.score, band: [last.score, last.score] });
    return out;
  }, [rows, forecast]);
  // one tick per month, on its first week
  const ticks = useMemo(() => data.filter((d, i) => i === 0 || month(d.week) !== month(data[i - 1].week)).map((d) => d.week), [data]);
  const vals = data.flatMap((d) => [d.score, d.band?.[0], d.band?.[1]]).filter((v) => v != null);
  const step = Math.max(1, Math.ceil((Math.max(...vals) - Math.min(...vals) + 2) / 5));
  const lo = Math.floor((Math.min(...vals) - 1) / step) * step;
  const hi = Math.ceil((Math.max(...vals) + 1) / step) * step;
  const yTicks = Array.from({ length: Math.round((hi - lo) / step) + 1 }, (_, i) => lo + i * step);
  const tick = { fontSize: 12.5, fill: c.label };

  return (
    <div className="cvx-yearchart" style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ top: 12, right: 12, left: -8, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={c.line} vertical={false} />
          <XAxis dataKey="week" ticks={ticks} tickFormatter={month} axisLine={false} tickLine={false} tick={tick} interval={0} tickMargin={10} />
          <YAxis domain={[lo, hi]} ticks={yTicks} axisLine={false} tickLine={false} tick={tick} width={44} tickFormatter={(v) => Math.round(v)} />
          <Tooltip cursor={{ stroke: c.ref, strokeWidth: 1, strokeDasharray: '3 3' }} content={<Tip labels={labels} color={color} period={period} unit={unit} />}
            animationDuration={350} animationEasing="ease-out" wrapperStyle={{ outline: 'none' }} />
          <Area dataKey="band" stroke="none" fill={FC} fillOpacity={0.12} isAnimationActive animationDuration={1200} />
          <Line type="monotone" dataKey="fc" name="Forecast" stroke={FC} strokeWidth={2} strokeDasharray="6 5" dot={false}
            activeDot={{ r: 4, strokeWidth: 0, fill: FC }} isAnimationActive animationDuration={1200} animationBegin={500} />
          <Line type="monotone" dataKey="score" name={labels?.score || 'Score'} stroke={color} strokeWidth={2.6} dot={period === 'month' ? { r: 3, strokeWidth: 0, fill: color } : false}
            activeDot={{ r: 5, strokeWidth: 2, stroke: c.surface, fill: color }} isAnimationActive animationDuration={1300} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
