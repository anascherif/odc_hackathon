// Map layers (design.md section 3): what colours a zone, and the legend of each layer.
import { BUCKETS, GREY_NE, bucketColour, gridLevel } from '../../lib/colours'

export const LAYERS = [
  { id: 'qoe', label: 'Customer experience', help: 'Share of measured customers below 65' },
  { id: 'network', label: 'Network QoS', help: 'Mean site QoS over the selected period' },
  { id: 'churn', label: 'Churn risk', help: 'Mean churn probability of the zone' },
  { id: 'complaints', label: 'Complaints', help: 'Complaints per 1,000 customers in the month' },
  { id: 'technologies', label: 'Technologies', help: 'Best technology on the site' },
]

const RAMP = ['#32c832', '#fc0', '#ff7900', '#cd3c14']
const ramp = (v, cuts) => (v == null ? GREY_NE : RAMP[cuts.findIndex((c) => v < c) === -1 ? 3 : cuts.findIndex((c) => v < c)])

export const TECH_COLOURS = { '5G': '#a885d8', '4G': '#4bb4e6', '3G': '#ffd200', '2G': '#999' }

export function bestTech(technos) {
  const t = String(technos || '')
  return ['5G', '4G', '3G', '2G'].find((x) => t.includes(x)) || null
}

export function layerColour(layer, row) {
  if (!row) return GREY_NE
  switch (layer) {
    case 'network':
      return row.mean_qos == null ? GREY_NE : gridLevel(row.mean_qos).bg
    case 'churn':
      return ramp(row.churn_rate, [0.05, 0.1, 0.2])
    case 'complaints':
      return ramp(row.complaints_per_1000, [20, 50, 100])
    case 'technologies':
      return TECH_COLOURS[bestTech(row.technos)] || GREY_NE
    default:
      return bucketColour(row.bucket)
  }
}

export function legendOf(layer) {
  switch (layer) {
    case 'network':
      return [
        { colour: '#32c832', label: '≥ 90' }, { colour: '#50be87', label: '80–90' }, { colour: '#fc0', label: '65–80' },
        { colour: '#ff7900', label: '50–65' }, { colour: '#cd3c14', label: '< 50' }, { colour: GREY_NE, label: 'Not evaluated' },
      ]
    case 'churn':
      return [{ colour: RAMP[0], label: '< 5 %' }, { colour: RAMP[1], label: '5–10 %' }, { colour: RAMP[2], label: '10–20 %' }, { colour: RAMP[3], label: '≥ 20 %' }, { colour: GREY_NE, label: 'No data' }]
    case 'complaints':
      return [{ colour: RAMP[0], label: '< 20' }, { colour: RAMP[1], label: '20–50' }, { colour: RAMP[2], label: '50–100' }, { colour: RAMP[3], label: '≥ 100' }, { colour: GREY_NE, label: 'No data' }]
    case 'technologies':
      return Object.entries(TECH_COLOURS).map(([k, c]) => ({ colour: c, label: k }))
    default:
      return BUCKETS.map((b) => ({ colour: b.colour, label: b.label }))
  }
}
