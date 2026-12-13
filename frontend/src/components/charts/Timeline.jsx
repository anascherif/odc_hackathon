import { useEffect, useMemo, useRef, useState } from 'react';
import { CategoryScale, Chart as ChartJS, Filler, LinearScale, LineElement, PointElement, Tooltip } from 'chart.js';
import { Line } from 'react-chartjs-2';
import { isNum, pct } from '@/lib/format';
import Segmented from '@/components/fx/Segmented';

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Filler, Tooltip);

const METRIC = {
  score: { key: 'mean_score', label: 'Mean score', fmt: (v) => `${v.toFixed(1)}/100`, colour: '#ff7900' },
  share: { key: 'share_below_65', label: 'Below 65', fmt: (v) => pct(v), colour: '#ff7900' },
};
const fmtWeek = (w) => new Date(w).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
const mean = (a) => (a.length ? a.reduce((s, x) => s + x, 0) / a.length : null);

/** National weekly series: play it, read any week, open an event's before / after. */
export default function Timeline({ rows, labels, forecast = [], effects = [] }) {
  const [metric, setMetric] = useState('score');
  const [cursor, setCursor] = useState(rows.length - 1);
  const [playing, setPlaying] = useState(false);
  const [event, setEvent] = useState(null);
  const [hover, setHover] = useState(null); // week under the pointer: read without moving the pinned week
  const timer = useRef(null);
  const m = { ...METRIC[metric], label: labels?.[metric] || METRIC[metric].label };
  const values = rows.map((r) => r[m.key]);
  const events = rows.map((r, i) => (r.event ? { i, label: r.event } : null)).filter(Boolean);

  useEffect(() => {
    if (!playing) return undefined;
    timer.current = setInterval(() => {
      setCursor((c) => {
        if (c >= rows.length - 1) { setPlaying(false); return c; }
        return c + 1;
      });
    }, 140);
    return () => clearInterval(timer.current);
  }, [playing, rows.length]);

  const play = () => {
    if (playing) { setPlaying(false); return; }
    if (cursor >= rows.length - 1) setCursor(0);
    setPlaying(true);
  };

  const plugin = useMemo(() => ({
    id: 'tlmarks',
    afterDatasetsDraw(chart) {
      const { ctx, chartArea: a, scales: { x } } = chart;
      ctx.save();
      events.forEach((e) => {
        const px = x.getPixelForValue(e.i);
        ctx.strokeStyle = 'rgba(255,255,255,.22)'; ctx.setLineDash([2, 4]); ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(px, a.top + 16); ctx.lineTo(px, a.bottom); ctx.stroke();
        ctx.setLineDash([]); ctx.fillStyle = '#ff7900';
        ctx.beginPath(); ctx.arc(px, a.top + 8, 4, 0, Math.PI * 2); ctx.fill();
      });
      const { y } = chart.scales;
      const pin = chart.$cursor ?? 0; const at = chart.$hover ?? pin;
      if (at !== pin) { // the pinned week stays as a faint line while the pointer reads another
        const px = x.getPixelForValue(pin);
        ctx.strokeStyle = 'rgba(255,255,255,.2)'; ctx.beginPath(); ctx.moveTo(px, a.top); ctx.lineTo(px, a.bottom); ctx.stroke();
      }
      const cx = x.getPixelForValue(at);
      ctx.strokeStyle = 'rgba(255,255,255,.55)'; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(cx, a.top); ctx.lineTo(cx, a.bottom); ctx.stroke();
      const v = chart.$values?.[at];
      if (v != null) {
        ctx.fillStyle = '#ff7900'; ctx.strokeStyle = '#14161b'; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(cx, y.getPixelForValue(v), 4.5, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      }
      ctx.restore();
    },
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }), [rows]);

  const chartRef = useRef(null);
  useEffect(() => {
    const c = chartRef.current;
    if (c) { c.$cursor = cursor; c.$hover = hover; c.$values = values; c.update('none'); }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cursor, hover, metric]);

  const pinAt = (i) => {
    const n = Math.max(0, Math.min(rows.length - 1, i));
    setPlaying(false); setCursor(n);
    setEvent(events.find((e) => e.i === n) || null);
  };
  const onKey = (e) => {
    const to = { ArrowLeft: cursor - 1, ArrowRight: cursor + 1, Home: 0, End: rows.length - 1,
      PageUp: cursor - 4, PageDown: cursor + 4 }[e.key];
    if (to !== undefined) { e.preventDefault(); setHover(null); pinAt(to); } else if (e.key === ' ') { e.preventDefault(); play(); }
  };

  const played = values.map((v, i) => (i <= cursor ? v : null));
  // M8 forecast: weeks after the last observed one, network score only (dashed P50, band P10-P90)
  const lastWeek = rows[rows.length - 1]?.week;
  const fc = metric === 'score' ? (forecast || []).filter((f) => f.week > lastWeek) : [];
  const pad = (arr) => [...arr, ...fc.map(() => null)];
  const joinAt = (k) => [...rows.map((_, i) => (i === rows.length - 1 ? values[i] : null)), ...fc.map((f) => f[k])];
  const fcSets = fc.length ? [
    { data: joinAt('p90'), borderColor: 'rgba(255,121,0,0)', pointRadius: 0, fill: '+1', backgroundColor: 'rgba(255,121,0,.14)', tension: 0.3 },
    { data: joinAt('p10'), borderColor: 'rgba(255,121,0,0)', pointRadius: 0, fill: false, tension: 0.3 },
    { data: joinAt('p50'), borderColor: '#ff7900', borderDash: [6, 5], borderWidth: 2, pointRadius: 0, fill: false, tension: 0.3 },
  ] : [];
  const data = {
    labels: [...rows.map((r) => fmtWeek(r.week)), ...fc.map((f) => fmtWeek(f.week))],
    datasets: [...fcSets,
      { data: pad(values), borderColor: 'rgba(255,255,255,.14)', borderWidth: 1.5, pointRadius: 0, tension: 0.35 },
      { data: pad(played), borderColor: m.colour, borderWidth: 2.5, pointRadius: 0, tension: 0.35, fill: 'origin',
        backgroundColor: (c) => { const { ctx, chartArea } = c.chart; if (!chartArea) return 'transparent'; const g = ctx.createLinearGradient(0, chartArea.top, 0, chartArea.bottom); g.addColorStop(0, `${m.colour}30`); g.addColorStop(1, `${m.colour}00`); return g; } },
    ],
  };
  const span = [...values, ...fc.flatMap((f) => [f.p10, f.p90])].filter(isNum);
  const lo = Math.floor(Math.min(...span) - 1.5); const hi = Math.ceil(Math.max(...span) + 1.5);
  const options = {
    maintainAspectRatio: false, animation: false,
    interaction: { mode: 'index', intersect: false },
    onHover: (evt, _els, chart) => {
      if (playing) return;
      const i = Math.round(chart.scales.x.getValueForPixel(evt.x));
      setHover(i >= 0 && i < rows.length ? i : null);
    },
    onClick: (_, els, chart) => {
      const i = Math.min(rows.length - 1, els[0]?.index ?? Math.round(chart.scales.x.getValueForPixel(_.x)));
      setPlaying(false); setCursor(i);
      const ev = events.find((e) => Math.abs(e.i - i) <= 1);
      setEvent(ev || null);
    },
    plugins: { legend: { display: false }, tooltip: { enabled: false } },
    scales: {
      x: { grid: { display: false }, ticks: { maxTicksLimit: 12, maxRotation: 0 } },
      y: { min: Math.max(0, lo), max: Math.min(100, hi), grid: { color: 'rgba(255,255,255,.05)' }, border: { display: false } },
    },
  };

  const at = hover ?? cursor;
  const cur = rows[at];
  const prev = rows[Math.max(0, at - 4)];
  // official before / during / after (D16 event_effects) when the event is in that table
  const official = event && metric === 'score' && effects.find((e) => event.label.split(' · ').includes(e.event));
  const ba = event && !official && (() => {
    const before = mean(values.slice(Math.max(0, event.i - 4), event.i).filter(isNum));
    const after = mean(values.slice(event.i, event.i + 4).filter(isNum));
    return { before, after };
  })();

  return (
    <div>
      <div className="d-flex align-items-center gap-3 mb-2">
        <button type="button" className="nv-play" onClick={play} aria-label={playing ? 'Pause' : 'Play the year'}>
          <span className="icon">{playing ? 'pause' : 'play_arrow'}</span>
        </button>
        <div className="nv-readout">
          <span className="caption">Week of {fmtWeek(cur.week)}</span>
          <strong>{m.fmt(cur[m.key])}</strong>
          {at >= 4 && <span className="caption">{(cur[m.key] - prev[m.key] >= 0 ? '▲ +' : '▼ ')}{Math.abs(cur[m.key] - prev[m.key]).toFixed(1)} over 4 weeks</span>}
          {cur.event && <span className="nv-evtag"><span className="icon">flag</span>{cur.event}</span>}
        </div>
        <div className="ms-auto"><Segmented label="Metric" value={metric} onChange={setMetric} options={Object.entries(METRIC).map(([k, v]) => [k, labels?.[k] || v.label])} /></div>
      </div>
      <div className="nv-tl" style={{ height: 210 }} tabIndex={0} role="slider" aria-label="Week" aria-valuemin={0} aria-valuemax={rows.length - 1}
        aria-valuenow={cursor} aria-valuetext={`Week of ${fmtWeek(rows[cursor].week)}: ${m.fmt(values[cursor])}`}
        onKeyDown={onKey} onMouseLeave={() => setHover(null)}>
        <Line ref={chartRef} data={data} options={options} plugins={[plugin]} />
      </div>
      <div className="caption mt-1">Point at any week to read it, click to pin it. With the chart focused: <kbd className="nv-kbd">←</kbd> <kbd className="nv-kbd">→</kbd> one week, <kbd className="nv-kbd">PgUp</kbd> <kbd className="nv-kbd">PgDn</kbd> four, <kbd className="nv-kbd">space</kbd> plays.</div>
      <div className="d-flex flex-wrap gap-2 mt-2">
        {events.map((e) => (
          <button key={e.i} type="button" className={`nv-evchip${event?.i === e.i ? ' on' : ''}`} onClick={() => { setPlaying(false); setCursor(e.i); setEvent(event?.i === e.i ? null : e); }}>
            <span className="icon">flag</span>{e.label}<span className="caption ms-1">{fmtWeek(rows[e.i].week)}</span>
          </button>
        ))}
      </div>
      {official && (
        <div className="nv-beforeafter">
          <div><span className="caption">Before</span><strong>{official.before ?? '—'}</strong></div>
          <span className="icon">arrow_forward</span>
          <div><span className="caption">During</span><strong>{official.during ?? '—'}</strong></div>
          <span className="icon">arrow_forward</span>
          <div><span className="caption">After</span><strong>{official.after ?? '—'}</strong></div>
          <div className="caption ms-auto" style={{ maxWidth: 300 }}>Network score <em>associated with</em> “{official.event}” ({official.date_from} to {official.date_to}){official.days_before < 14 ? `; only ${official.days_before} days of data before it` : ''}. Not a proven cause.</div>
        </div>
      )}
      {ba && isNum(ba.before) && isNum(ba.after) && (
        <div className="nv-beforeafter">
          <div><span className="caption">4 weeks before</span><strong>{m.fmt(ba.before)}</strong></div>
          <span className="icon">arrow_forward</span>
          <div><span className="caption">4 weeks after</span><strong>{m.fmt(ba.after)}</strong></div>
          <div className="caption ms-auto" style={{ maxWidth: 300 }}>Gap of {(ba.after - ba.before).toFixed(1)} {metric === 'score' ? 'points' : 'pts of share'} <em>associated with</em> “{event.label}”. Not a proven cause.</div>
        </div>
      )}
    </div>
  );
}
