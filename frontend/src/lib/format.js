// Wording rules from design.md section 7: "72/100", "38 %", "12,400 TND".

const nf0 = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 })
const nf1 = new Intl.NumberFormat('en-US', { maximumFractionDigits: 1 })

const missing = (v) => v === null || v === undefined || Number.isNaN(v)

export const fmtScore = (v) => (missing(v) ? 'n.e.' : `${nf0.format(v)}/100`)
export const fmtShare = (v) => (missing(v) ? 'n.e.' : `${nf0.format(v * 100)} %`)
export const fmtTnd = (v) => (missing(v) ? '—' : `${nf0.format(v)} TND`)
export const fmtInt = (v) => (missing(v) ? '—' : nf0.format(v))
export const fmtNum = (v) => (missing(v) ? '—' : nf1.format(v))

export function fmtDelta(cur, prev) {
  if (missing(cur) || missing(prev)) return null
  const d = cur - prev
  const arrow = d > 0.05 ? '▲' : d < -0.05 ? '▼' : '■'
  return `${arrow} ${d > 0 ? '+' : ''}${nf1.format(d)} pts`
}
