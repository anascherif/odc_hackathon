import { useEffect, useMemo, useRef, useState } from 'react';
import { CategoryScale, Chart as ChartJS, Filler, LinearScale, LineElement, PointElement, Tooltip } from 'chart.js';
import { Line } from 'react-chartjs-2';
import { isNum, pct } from '@/lib/format';
import { useTheme } from '@/state/theme';

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Filler, Tooltip);

// up: which way is good. The tiles double as the series picker (21st "Metric Trend Chart" pattern).
const METRIC = {
  score: { key: 'mean_score', label: 'Mean score', fmt: (v) => `${v.toFixed(1)}/100`, short: (v) => v.toFixed(1), unit: '/100', colour: '#ff7900', up: 'good', pts: 'pts' },
  share: { key: 'share_below_65', label: 'Below 65', fmt: (v) => pct(v), short: (v) => v.toFixed(1), unit: '%', colour: '#ff7900', up: 'bad', pts: 'pts of share' },
};
const KEYS = Object.keys(METRIC);

/** National weekly rows as CSV: aggregates only, nothing about a customer. */
function downloadCsv(rows, forecast) {
  const head = ['week', 'mean_score', 'share_below_65', 'measured_customers', 'event', 'forecast_p10', 'forecast_p50', 'forecast_p90'];
  const q = (v) => (v == null ? '' : /[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v));
  const body = [...rows.map((r) => [r.week, r.mean_score, r.share_below_65, r.measured, r.event]),
    ...forecast.map((f) => [f.week, '', '', '', 'forecast', f.p10, f.p50, f.p90])];
  const blob = new Blob([[head, ...body].map((r) => r.map(q).join(',')).join('\n')], { type: 'text/csv' });
  const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(blob), download: 'national_weekly.csv' });
  a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 500);
}
const fmtWeek = (w) => new Date(w).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
const mean = (a) => (a.length ? a.reduce((s, x) => s + x, 0) / a.length : null);

/** National weekly series: play it, read any week, open an event's before / after. */
export default function Timeline({ rows, labels, forecast = [], effects = [] }) {
  const { c } = useTheme();
  const [metric, setMetric] = useState('score');
  const [cursor, setCursor] = useState(rows.length - 1);
  const [playing, setPlaying] = useState(false);
  const [event, setEvent] = useState(null);
  const [hover, setHover] = useState(null); // week under the pointer: read without moving the pinned week
  const [table, setTable] = useState(false);
  const tabs = useRef({});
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
        ctx.strokeStyle = c.faint; ctx.setLineDash([2, 4]); ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(px, a.top + 16); ctx.lineTo(px, a.bottom); ctx.stroke();
        ctx.setLineDash([]); ctx.fillStyle = '#ff7900';
        ctx.beginPath(); ctx.arc(px, a.top + 8, 4, 0, Math.PI * 2); ctx.fill();
      });
      const { y } = chart.scales;
      const pin = chart.$cursor ?? 0; const at = chart.$hover ?? pin;
      if (at !== pin) { // the pinned week stays as a faint line while the pointer reads another
        const px = x.getPixelForValue(pin);
        ctx.strokeStyle = c.faint; ctx.beginPath(); ctx.moveTo(px, a.top); ctx.lineTo(px, a.bottom); ctx.stroke();
      }
      const cx = x.getPixelForValue(at);
      ctx.strokeStyle = c.ref; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(cx, a.top); ctx.lineTo(cx, a.bottom); ctx.stroke();
      const v = chart.$values?.[at];
      if (v != null) {
        ctx.fillStyle = '#ff7900'; ctx.strokeStyle = c.surface; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(cx, y.getPixelForValue(v), 4.5, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      }
      ctx.restore();
    },
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }), [rows, c]);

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
      { data: pad(values), borderColor: c.line, borderWidth: 1.5, pointRadius: 0, tension: 0.35 },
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
      y: { min: Math.max(0, lo), max: Math.min(100, hi), grid: { color: c.grid }, border: { display: false } },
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
      <div className="nv-tl-head">
        <button type="button" className="nv-play" onClick={play} aria-label={playing ? 'Pause' : 'Play the year'}>
          <span className="icon">{playing ? 'pause' : 'play_arrow'}</span>
        </button>
        <div className="nv-tl-week">
          <span className="caption">Week of</span>
          <strong>{fmtWeek(cur.week)}</strong>
          {cur.event && <span className="nv-evtag"><span className="icon">flag</span>{cur.event}</span>}
        </div>
        <div className="nv-kpitabs" role="tablist" aria-label="Series">
          {KEYS.map((k, i) => {
            const d = METRIC[k]; const v = cur[d.key]; const was = prev[d.key];
            const delta = at >= 4 && isNum(v) && isNum(was) ? v - was : null;
            const tone = delta == null || Math.abs(delta) < 0.05 ? 'flat' : (delta > 0) === (d.up === 'good') ? 'good' : 'bad';
            const on = metric === k;
            return (
              <button key={k} ref={(el) => { tabs.current[k] = el; }} type="button" role="tab" aria-selected={on} tabIndex={on ? 0 : -1}
                className={`nv-kpitab${on ? ' on' : ''}`} onClick={() => setMetric(k)}
                onKeyDown={(e) => {
                  const j = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: KEYS.length - 1 }[e.key];
                  if (j === undefined) return;
                  e.preventDefault(); const n = KEYS[(j + KEYS.length) % KEYS.length]; setMetric(n); tabs.current[n]?.focus();
                }}>
                <span className="l"><i style={{ background: d.colour }} />{labels?.[k] || d.label}</span>
                <span className="v">{isNum(v) ? d.short(v) : '—'}<small>{d.unit}</small></span>
                <span className={`d ${tone}`}>
                  {delta == null ? '\u00a0' : <><span className="icon" aria-hidden="true">{tone === 'flat' ? 'trending_flat' : delta > 0 ? 'arrow_upward' : 'arrow_downward'}</span>{Math.abs(delta).toFixed(1)} {d.pts} · 4 wks</>}
                </span>
              </button>
            );
          })}
        </div>
      </div>
      <div className="nv-tl" style={{ height: 210 }} tabIndex={0} role="slider" aria-label="Week" aria-valuemin={0} aria-valuemax={rows.length - 1}
        aria-valuenow={cursor} aria-valuetext={`Week of ${fmtWeek(rows[cursor].week)}: ${m.fmt(values[cursor])}`}
        onKeyDown={onKey} onMouseLeave={() => setHover(null)}>
        <Line key={c.surface} ref={chartRef} data={data} options={options} plugins={[plugin]} />
      </div>
      <div className="nv-tl-foot">
        <span className="caption">Point at any week to read it, click to pin it. With the chart focused: <kbd className="nv-kbd">←</kbd> <kbd className="nv-kbd">→</kbd> one week, <kbd className="nv-kbd">PgUp</kbd> <kbd className="nv-kbd">PgDn</kbd> four, <kbd className="nv-kbd">space</kbd> plays.</span>
        <div className="ms-auto d-flex gap-1">
          <button type="button" className="nv-act" aria-expanded={table} aria-controls="tl-table" onClick={() => setTable((t) => !t)}>
            <span className="icon">table_rows</span>{table ? 'Hide table' : 'View as table'}
          </button>
          <button type="button" className="nv-act" onClick={() => downloadCsv(rows, fc)}><span className="icon">download</span>Export CSV</button>
        </div>
      </div>
      <div className="nv-collapse" data-open={table || undefined} id="tl-table" inert={!table}>
        <div className="nv-collapse-clip">
          <div className="nv-scroll nv-tl-table" style={{ maxHeight: 280 }}>
            <table className="nv-table">
              <thead><tr><th>Week</th><th className="num">{labels?.score || 'Mean score'}</th><th className="num">{labels?.share || 'Below 65'}</th><th className="num">Measured</th><th>Event</th></tr></thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={r.week} className={`click${i === cursor ? ' selected' : ''}`} onClick={() => pinAt(i)}>
                    <td>{fmtWeek(r.week)}</td><td className="num">{isNum(r.mean_score) ? r.mean_score.toFixed(1) : '—'}</td>
                    <td className="num">{isNum(r.share_below_65) ? pct(r.share_below_65) : '—'}</td><td className="num">{r.measured?.toLocaleString('en-US') ?? '—'}</td><td>{r.event || ''}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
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
