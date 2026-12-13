// Score levels, buckets and verdict colours for the dark theme. Colour always comes with a number and a label.

export const GRID = [
  { min: 90, label: 'Very good', c: '#4caf50' },
  { min: 80, label: 'Satisfactory', c: '#9ccc65' },
  { min: 65, label: 'Degraded', c: '#ffd54f' },
  { min: 50, label: 'Strongly degraded', c: '#ff9100' },
  { min: -Infinity, label: 'Critical', c: '#ef5350' },
];
export const NOT_EVALUATED = { label: 'Not evaluated', short: 'n.e.', c: '#8a8a8a' };

export function grid(score) {
  if (score === null || score === undefined || Number.isNaN(score)) return NOT_EVALUATED;
  return GRID.find((g) => score >= g.min);
}

export const BUCKETS = {
  lt10: { label: '< 10 %', c: '#4caf50' },
  '10to20': { label: '10–20 %', c: '#ffd54f' },
  '20to35': { label: '20–35 %', c: '#ff9100' },
  ge35: { label: '≥ 35 %', c: '#ef5350' },
  ne: { label: 'Not evaluated', c: '#8a8a8a' },
};

export const VERDICTS = {
  network: { label: 'Network', c: '#4fc3f7', owner: 'Radio team', icon: 'cell_tower' },
  device: { label: 'Device', c: '#b39ddb', owner: 'Commercial', icon: 'devices' },
  customer_side: { label: 'Customer side', c: '#f48fb1', owner: 'Customer care', icon: 'person' },
  low_usage: { label: 'Low usage', c: '#ffcc80', owner: 'Marketing', icon: 'trending_down' },
  undetermined: { label: 'Undetermined', c: '#8a8a8a', owner: '—', icon: 'help' },
};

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
