// Colour tokens from design.md section 3. Colour carries meaning; never decoration.

export const ORANGE = '#ff7900'
export const ORANGE_TEXT = '#f16e00'
export const GREY_NE = '#ccc'

export const GRID = [
  { id: 'very_good', min: 90, label: 'Very good', bg: '#32c832', fg: '#000' },
  { id: 'satisfactory', min: 80, label: 'Satisfactory', bg: '#50be87', fg: '#000' },
  { id: 'degraded', min: 65, label: 'Degraded', bg: '#fc0', fg: '#000' },
  { id: 'strongly_degraded', min: 50, label: 'Strongly degraded', bg: '#ff7900', fg: '#000' },
  { id: 'critical', min: 0, label: 'Critical', bg: '#cd3c14', fg: '#fff' },
]
export const NOT_EVALUATED = { id: 'not_evaluated', label: 'Not evaluated', short: 'n.e.', bg: GREY_NE, fg: '#000' }

export function gridLevel(score) {
  if (score === null || score === undefined || Number.isNaN(score)) return NOT_EVALUATED
  return GRID.find((g) => score >= g.min) || GRID[GRID.length - 1]
}

export const BUCKETS = [
  { id: 'lt10', label: '< 10 %', colour: '#32c832' },
  { id: '10to20', label: '10–20 %', colour: '#fc0' },
  { id: '20to35', label: '20–35 %', colour: '#ff7900' },
  { id: 'ge35', label: '≥ 35 %', colour: '#cd3c14' },
  { id: 'not_evaluated', label: 'Not evaluated', colour: GREY_NE },
]
export const bucketColour = (id) => (BUCKETS.find((b) => b.id === id) || BUCKETS[4]).colour

export const VERDICTS = {
  network: { label: 'Network', colour: '#4bb4e6' },
  device: { label: 'Device', colour: '#a885d8' },
  customer_side: { label: 'Customer side', colour: '#ffb4e6' },
  undetermined: { label: 'Undetermined', colour: GREY_NE },
}

export const SERIES = ['#4bb4e6', '#50be87', '#a885d8', '#ffd200', '#ffb4e6']
