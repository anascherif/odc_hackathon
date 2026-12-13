// KPI blind spots (plan idea 6, task F11): site QoS on x, customer pain on y.
import { useEffect, useRef, useState } from 'react'
import { api, filterParams } from '../../lib/api'
import { fmtInt, fmtShare } from '../../lib/format'
import { useStore } from '../../state/store'
import { ErrorAlert, Loading } from '../common/States'

const Q = {
  green_angry: { label: 'Green but angry', colour: '#ff7900' },
  red_angry: { label: 'Red and angry', colour: '#cd3c14' },
  red_calm: { label: 'Red but calm', colour: '#999' },
  green_calm: { label: 'Green and calm', colour: '#50be87' },
}

export default function Quadrant({ onOpenSite }) {
  const { state } = useStore()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const canvas = useRef(null)
  const chart = useRef(null)

  useEffect(() => {
    const ctl = new AbortController()
    setData(null); setError(null)
    api.get('/quadrant', filterParams(state.filters), { signal: ctl.signal }).then(setData).catch((e) => e.name !== 'AbortError' && setError(e))
    return () => ctl.abort()
  }, [state.filters])

  useEffect(() => {
    if (!data || !canvas.current) return
    let destroyed = false
    ;(async () => {
      const { Chart } = await import('chart.js/auto')
      if (destroyed) return
      chart.current?.destroy()
      const sets = Object.entries(Q).map(([k, q]) => ({
        label: q.label, backgroundColor: q.colour,
        data: data.sites.filter((s) => s.quadrant === k).map((s) => ({ x: s.qos, y: s.pain * 100, r: Math.max(3, Math.sqrt(s.below_65) * 1.5), site: s })),
      }))
      const lines = {
        id: 'cuts',
        afterDraw(c) {
          const { ctx, chartArea: a, scales: { x, y } } = c
          ctx.save(); ctx.strokeStyle = '#666'; ctx.setLineDash([4, 4])
          const px = x.getPixelForValue(data.cuts.qos); ctx.beginPath(); ctx.moveTo(px, a.top); ctx.lineTo(px, a.bottom); ctx.stroke()
          if (data.cuts.pain != null) { const py = y.getPixelForValue(data.cuts.pain * 100); ctx.beginPath(); ctx.moveTo(a.left, py); ctx.lineTo(a.right, py); ctx.stroke() }
          ctx.restore()
        },
      }
      chart.current = new Chart(canvas.current, {
        type: 'bubble', data: { datasets: sets }, plugins: [lines],
        options: {
          animation: false, maintainAspectRatio: false,
          scales: { x: { title: { display: true, text: 'Site QoS, last 30 KPI days (/100)' } }, y: { title: { display: true, text: 'Share of measured customers below 65 (%)' } } },
          plugins: { tooltip: { callbacks: { label: (ctx) => { const s = ctx.raw.site; return `${s.site_code} ${s.ville || ''}: QoS ${s.qos}, ${fmtShare(s.pain)} below 65 (${s.below_65}/${s.measured})` } } } },
          onClick: (_, els) => { const el = els[0]; if (el) onOpenSite?.(sets[el.datasetIndex].data[el.index].site.site_code) },
        },
      })
    })()
    return () => { destroyed = true; chart.current?.destroy(); chart.current = null }
  }, [data, onOpenSite])

  if (error) return <ErrorAlert error={error} />
  if (!data) return <Loading lines={6} />
  return (
    <div>
      <p className="nv-caption">{data.rule}. Framing: {data.framing}.</p>
      <div className="d-flex gap-3 mb-2 flex-wrap">
        {Object.entries(Q).map(([k, q]) => <span key={k}><span className="nv-swatch" style={{ background: q.colour }} />{q.label}: <strong>{fmtInt(data.counts[k])}</strong></span>)}
      </div>
      <div style={{ height: 460 }}><canvas ref={canvas} aria-label="Quadrant of sites" role="img" /></div>
      {data.hero ? (
        <div className="nv-callout mt-3">
          <strong>Site to open first: {data.hero.site_code} · {data.hero.ville}</strong> ({Q[data.hero.quadrant].label}) — QoS {data.hero.qos}/100 while {fmtShare(data.hero.pain)} of its {fmtInt(data.hero.measured)} measured customers are below 65.
          <button type="button" className="btn btn-sm btn-outline-secondary ms-2" onClick={() => onOpenSite?.(data.hero.site_code)}>Open site</button>
          <div className="nv-caption">{data.hero_rule}</div>
        </div>
      ) : null}
    </div>
  )
}
