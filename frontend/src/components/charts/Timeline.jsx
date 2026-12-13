// Heartbeat timeline (plan idea 8, task F6): national weekly QoS and monthly partial score, tagged events,
// a dotted line at 65, and playback that moves the shared period filter (so the map follows).
import { useEffect, useRef, useState } from 'react'
import { api } from '../../lib/api'
import { useStore } from '../../state/store'
import { ErrorAlert, Loading } from '../common/States'

export default function Timeline({ level = 'national', zoneId = 'TN', height = 300 }) {
  const { state, actions } = useStore()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [playing, setPlaying] = useState(false)
  const canvas = useRef(null)
  const chart = useRef(null)
  const product = state.filters.product

  useEffect(() => {
    const ctl = new AbortController()
    setData(null); setError(null)
    api.get('/timeline', { level, zone_id: zoneId, product }, { signal: ctl.signal }).then(setData).catch((e) => e.name !== 'AbortError' && setError(e))
    return () => ctl.abort()
  }, [level, zoneId, product])

  // Playback over months: the period filter moves, every screen follows.
  useEffect(() => {
    if (!playing) return undefined
    const months = state.meta?.periods.month || []
    const t = setInterval(() => {
      const i = months.indexOf(state.filters.period)
      if (state.filters.periodType !== 'month' || i < 0 || i >= months.length - 1) actions.setFilters({ periodType: 'month', period: months[0] })
      else actions.setFilters({ period: months[i + 1] })
    }, 1200)
    return () => clearInterval(t)
  }, [playing, state.filters.period, state.filters.periodType, state.meta, actions])

  useEffect(() => {
    if (!data || !canvas.current) return
    let destroyed = false
    ;(async () => {
      const { Chart } = await import('chart.js/auto')
      if (destroyed) return
      chart.current?.destroy()
      const weeks = data.weeks
      const labels = weeks.map((w) => w.week)
      const weekOfMonth = (m) => { const s = String(m); return `${s.slice(0, 4)}-${s.slice(4)}` }
      const monthly = new Map(data.months.map((m) => [weekOfMonth(m.month), m]))
      // Monthly partial score drawn on the weeks of its month.
      const weekMonth = (w) => { const [y, n] = w.split('-W').map(Number); const d = new Date(Date.UTC(y, 0, 4 + (n - 1) * 7)); return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, '0')}` }
      const partial = weeks.map((w) => monthly.get(weekMonth(w.week))?.mean_partial ?? null)
      const selected = state.filters.periodType === 'month' ? state.filters.period : null
      const events = {
        id: 'events',
        afterDraw(c) {
          const { ctx, chartArea: a, scales: { x, y } } = c
          ctx.save()
          const py = y.getPixelForValue(65)
          ctx.setLineDash([2, 3]); ctx.strokeStyle = '#000'; ctx.beginPath(); ctx.moveTo(a.left, py); ctx.lineTo(a.right, py); ctx.stroke()
          ctx.setLineDash([]); ctx.font = '11px Helvetica Neue, Arial'; ctx.fillStyle = '#555'
          data.events.forEach((ev, k) => {
            const i = labels.findIndex((l) => weekMonth(l) >= ev.start.slice(0, 7) && l >= isoWeek(ev.start))
            if (i < 0) return
            const px = x.getPixelForValue(i)
            ctx.fillRect(px, a.top, 1, 6); ctx.fillText(ev.label, px + 3, a.top + 10 + (k % 2) * 12)
          })
          if (selected) {
            const idx = labels.map((l, i) => [weekMonth(l), i]).filter(([m]) => m === selected).map(([, i]) => i)
            if (idx.length) { ctx.fillStyle = 'rgba(255,121,0,0.12)'; const x0 = x.getPixelForValue(idx[0]); const x1 = x.getPixelForValue(idx[idx.length - 1]); ctx.fillRect(x0, a.top, Math.max(4, x1 - x0), a.bottom - a.top) }
          }
          ctx.restore()
        },
      }
      chart.current = new Chart(canvas.current, {
        type: 'line', plugins: [events],
        data: { labels, datasets: [
          { label: 'Site QoS (weekly)', data: weeks.map((w) => w.mean_qos), borderColor: '#4bb4e6', pointRadius: 0, tension: 0.2 },
          { label: 'Partial score (monthly, behaviour + QoS)', data: partial, borderColor: '#ff7900', pointRadius: 0, stepped: true },
        ] },
        options: { animation: false, maintainAspectRatio: false, interaction: { mode: 'index', intersect: false },
          scales: { y: { suggestedMin: 40, suggestedMax: 100, title: { display: true, text: '/100' } }, x: { ticks: { maxTicksLimit: 14 } } } },
      })
    })()
    return () => { destroyed = true; chart.current?.destroy(); chart.current = null }
  }, [data, state.filters.period, state.filters.periodType])

  if (error) return <ErrorAlert error={error} />
  if (!data) return <Loading lines={5} />
  return (
    <div>
      <div className="d-flex align-items-center gap-2 mb-1">
        <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => setPlaying(!playing)} aria-pressed={playing}>{playing ? 'Pause' : 'Play months'}</button>
        <span className="nv-caption">{data.zone_name} · {state.filters.periodType} {state.filters.period}</span>
      </div>
      <div style={{ height }}><canvas ref={canvas} role="img" aria-label="National timeline" /></div>
      <div className="nv-caption">{data.notes.join(' ')} {data.forecast_note}</div>
    </div>
  )
}

function isoWeek(dateStr) {
  const d = new Date(`${dateStr}T00:00:00Z`)
  const day = (d.getUTCDay() + 6) % 7
  d.setUTCDate(d.getUTCDate() - day + 3)
  const firstThursday = new Date(Date.UTC(d.getUTCFullYear(), 0, 4))
  const week = 1 + Math.round(((d - firstThursday) / 86400000 - 3 + ((firstThursday.getUTCDay() + 6) % 7)) / 7)
  return `${d.getUTCFullYear()}-W${String(week).padStart(2, '0')}`
}
