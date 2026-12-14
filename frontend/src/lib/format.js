// Colour roles for data. Colour sits on marks (ticks, bars, fills); numbers and labels stay in text inks.
// - GRID: the brief's five score levels, exactly as config/thresholds.yaml declares them (source: brief).
// - BUCKETS: share of measured customers below 65, read as a traffic light (green = few, red = many).
//   GRID and BUCKETS keep the original map colours (green / yellow / orange / red), at the user's request.
// - VERDICTS: categorical, fixed order, validated all-pairs for colour-blind separation; "undetermined" is neutral.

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
  network: { label: 'Network', c: '#338ced', owner: 'Radio team', icon: 'cell_tower' },
  device: { label: 'Device', c: '#e24d8b', owner: 'Commercial', icon: 'devices' },
  customer_side: { label: 'Customer side', c: '#d28e05', owner: 'Customer care', icon: 'person' },
  // olive: the only 4th hue that passes the colour-blind check next to blue, pink and amber without reading as a status colour
  low_usage: { label: 'Low usage', c: '#627127', owner: 'Marketing', icon: 'trending_down' },
  undetermined: { label: 'Undetermined', c: '#5d6370', owner: '—', icon: 'help' },
};

// Why a customer is unhappy, in plain words. Each line restates the triage rule (pipeline/insights/triage.py,
// low usage: backend/services/zones.py verdict_split), so it stays true when someone reads the code.
export const VERDICT_WHY = {
  network: 'Other customers on the same mast are unhappy too, the mast itself measures poorly, or an outage hit it. The problem is the network around them, not the person or their phone.',
  device: 'The mast works well for everyone else, but people with the same phone or box model do clearly worse than their neighbours, and this holds on many sites. The device is what holds them back.',
  customer_side: 'Network and device are fine, but the account explains it: a prepaid line with no top-up in November, an option they stopped buying, a line unused for 30 days, or a Maxbox whose connection is unstable.',
  low_usage: 'When they use the line, the experience is good. They simply use it very little, and that pulls their overall score down. This is a matter of offer and usage, not quality.',
  undetermined: 'We cannot say yet: fewer than 20 measured neighbours to compare them with, or everything we can check (mast, device, account) looks fine.',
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
