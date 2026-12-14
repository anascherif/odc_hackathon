import { isNum } from '@/lib/format';

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sept', 'Oct', 'Nov', 'Dec'];
export const FAMILY = { technical: 'Technical', technique: 'Technical', commercial: 'Commercial', commerciale: 'Commercial',
  cancellation: 'Cancellation', resiliation: 'Cancellation', termination: 'Cancellation', other: 'Other', autre: 'Other', unclassified: 'Not classified', untyped: 'Not classified' };

export const money = (v) => (isNum(v) ? Math.round(v).toLocaleString('en-US') : '—');
export const shortDate = (s) => { const d = new Date(`${s}T00:00:00`); return Number.isNaN(d.getTime()) ? s : `${MONTHS[d.getMonth()]} ${d.getDate()}`; };
export const segmentTone = (id) => { const n = Number(String(id).slice(1, 2)); return n >= 7 ? 'red' : n >= 5 ? 'orange' : n >= 3 ? 'yellow' : 'green'; };
export const segmentName = (id) => String(id).replace(/^S\d_/, '').replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase());

/** Tags of the "Plan & segment" column: the plan, the risk segment, "New". Two shown, the rest as +N. */
export function customerTags(r) {
  const tags = [[r.offer_name || (r.product === 'maxbox' ? 'Maxbox' : 'Mobile'), r.product === 'maxbox' ? 'blue' : 'purple', r.product === 'maxbox' ? 'Maxbox line' : 'Mobile line']];
  if (r.segment) tags.push([segmentName(r.segment), segmentTone(r.segment), `${r.segment.slice(0, 2)}: risk segment of a technical contact next month (S1 lowest, S8 highest)`]);
  if (r.is_new) tags.push(['New', 'amber', 'New customer']);
  return tags;
}

