// Colour always comes with a number and a label.

export const GRID = [
  { min: 90, label: 'Very good', bg: '#32c832', fg: '#000' },
  { min: 80, label: 'Satisfactory', bg: '#50be87', fg: '#000' },
  { min: 65, label: 'Degraded', bg: '#ffcc00', fg: '#000' },
  { min: 50, label: 'Strongly degraded', bg: '#ff7900', fg: '#000' },
  { min: -Infinity, label: 'Critical', bg: '#cd3c14', fg: '#fff' },
];
export const NOT_EVALUATED = { label: 'Not evaluated', short: 'n.e.', bg: '#cccccc', fg: '#000' };

export function grid(score) {
  if (score === null || score === undefined || Number.isNaN(score)) return NOT_EVALUATED;
  return GRID.find((g) => score >= g.min);
}

export const BUCKETS = {
  lt10: { label: '< 10 %', bg: '#32c832', fg: '#000' },
  '10to20': { label: '10–20 %', bg: '#ffcc00', fg: '#000' },
  '20to35': { label: '20–35 %', bg: '#ff7900', fg: '#000' },
  ge35: { label: '≥ 35 %', bg: '#cd3c14', fg: '#fff' },
  ne: { label: 'Not evaluated', bg: '#cccccc', fg: '#000' },
};

export const VERDICTS = {
  network: { label: 'Network', bg: '#4bb4e6', owner: 'Radio team' },
  device: { label: 'Device', bg: '#a885d8', owner: 'Commercial' },
  customer_side: { label: 'Customer side', bg: '#ffb4e6', owner: 'Customer care' },
  undetermined: { label: 'Undetermined', bg: '#cccccc', owner: '—' },
};

export const SERIES = ['#4bb4e6', '#50be87', '#a885d8', '#ffd200', '#ffb4e6'];

const nf0 = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 });
const nf1 = new Intl.NumberFormat('en-US', { maximumFractionDigits: 1, minimumFractionDigits: 1 });

export const isNum = (v) => v !== null && v !== undefined && !Number.isNaN(v);
export const num = (v) => (isNum(v) ? nf0.format(v) : '—');
export const score = (v) => (isNum(v) ? `${Math.round(v)}/100` : 'n.e.');
export const pct = (v, digits = 1) => (isNum(v) ? `${digits ? nf1.format(v) : nf0.format(v)} %` : '—');
export const tnd = (v) => (isNum(v) ? `${nf0.format(v)} TND` : '—');
export const prob = (v) => (isNum(v) ? `${Math.round(v * 100)} %` : '—');
export const trend = (v) => (isNum(v) ? `${v > 0 ? '▲ +' : v < 0 ? '▼ ' : '■ '}${nf1.format(v)}` : '');
export const date = (v) => (v ? String(v).slice(0, 10) : '—');
