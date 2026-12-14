import { useState } from 'react';
import Link from 'next/link';
import Layout from '@/components/layout/Layout';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { num, pct } from '@/lib/format';
import { Async } from '@/components/ui/States';
import { IrritantsSkeleton } from '@/components/ui/Skeleton';
import HBars from '@/components/charts/HBars';
import Breakdown from '@/components/charts/Breakdown';
import Ticker from '@/components/fx/Ticker';
import Spark from '@/components/fx/Spark';
import MonthlyBars, { familyColours } from '@/components/charts/MonthlyBars';
import { useTheme } from '@/state/theme';

const FAMILY = { technical: 'Technical', commercial: 'Commercial', termination: 'Termination', billing: 'Billing', unclassified: 'Not classified yet', other: 'Other' };
// the headline part (confirmed) carries the accent; the others step back. No traffic-light green/red: this is a share, not a status.
const CONFIRMED = { confirmed: ['Confirmed by measurements', 'accent'], not_confirmed: ['Not confirmed', 'ink'], not_measurable: ['Not measurable', 'quiet'] };

const MONTH = (m) => new Date(`${String(m).slice(0, 4)}-${String(m).slice(4)}-01`).toLocaleDateString('en-GB', { month: 'short' });

/** Journeys (M10): new customers whose start went wrong, and the named usage trajectories. */
function Journeys({ j }) {
  const maxP = Math.max(...j.profiles.map((p) => p.n), 1);
  const maxB = Math.max(...j.breaks.map((b) => b.n), 1);
  return (
    <div className="row g-3 mt-0">
      <div className="col-5">
        <div className="nv-box h-100 mb-0">
          <h2><span className="icon">flag</span>Bad starts<Link href="/customers?preset=bad_start" className="ms-auto" style={{ fontSize: 13 }}>See the list</Link></h2>
          <div className="d-flex align-items-baseline gap-2 mb-2">
            <strong style={{ fontSize: 28 }}>{num(j.bad_starts)}</strong>
            <span className="caption">of {num(j.new_customers)} new customers ({pct((100 * j.bad_starts) / Math.max(j.new_customers, 1))}) started badly</span>
          </div>
          <div className="caption mb-1">Most frequent reasons</div>
          <HBars rows={j.reasons.map((r) => ({ label: r.reason, value: r.n }))} format={num} labelWidth={290} />
          <div className="caption mt-2">Detected from the first three months: usage, top-ups, contacts, line state (M10).</div>
        </div>
      </div>
      <div className="col-7">
        <div className="nv-box h-100 mb-0">
          <h2><span className="icon">timeline</span>Trajectories</h2>
          <table className="nv-table">
            <thead><tr><th>Profile</th><th>Customers</th><th className="num">Pattern broke</th></tr></thead>
            <tbody>{j.profiles.map((p) => (
              <tr key={p.profile}>
                <td><strong>{p.profile}</strong></td>
                <td><div className="nv-mini"><i style={{ width: `${(100 * p.n) / maxP}%` }} /><span>{num(p.n)}</span></div></td>
                <td className="num">{num(p.broke)} <span className="caption">({pct((100 * p.broke) / Math.max(p.n, 1), 0)})</span></td>
              </tr>
            ))}</tbody>
          </table>
          {j.breaks.length > 0 && (
            <>
              <div className="caption mt-3 mb-1">Month the pattern broke</div>
              <div className="nv-breaks">{j.breaks.map((b) => (
                <div key={b.month} title={`${num(b.n)} customers`}><i style={{ height: `${(100 * b.n) / maxB}%` }} /><span>{MONTH(b.month)}</span></div>
              ))}</div>
            </>
          )}
          <div className="caption mt-2">Profiles named from monthly usage, top-ups and SOS credit (M10). A break is the month a customer left their usual pattern.</div>
        </div>
      </div>
    </div>
  );
}

function Counter({ value, label, note, href, icon, extra, series }) {
  return (
    <div className="nv-stat">
      <div className="top"><span>{label}</span><span className="icon">{icon}</span></div>
      <div className="big-row"><div className="big"><Ticker value={value} />{extra}</div><Spark series={series} /></div>
      <div className="sub caption">{note}</div>
      {href && <Link href={href}>See the list<span className="icon">chevron_right</span></Link>}
    </div>
  );
}

export default function Irritants() {
  const { filters } = useFilters();
  const q = useApi('/insights/complaints', filters);
  const [family, setFamily] = useState(null); // one family followed across the bars and the months
  const FAMILY_COLOURS = familyColours(useTheme().theme);
  return (
    <Layout title="Irritants">
      <Async q={q} skeleton={<IrritantsSkeleton />}>
        {(d) => {
          const confirmedTotal = d.confirmed.reduce((s, r) => s + r.n, 0);
          const measurable = d.confirmed.filter((r) => r.confirmed === 'confirmed' || r.confirmed === 'not_confirmed').reduce((s, r) => s + r.n, 0);
          const conf = d.confirmed.find((r) => r.confirmed === 'confirmed')?.n || 0;
          return (
            <>
              <div className="row g-3 mb-3">
                <div className="col-3"><Counter icon="volume_off" value={d.silent_sufferers} label="Silent sufferers" note="QoE below 65, no contact in 3 months, high churn risk. They will not call: we call them." href="/customers?preset=silent" /></div>
                <div className="col-3"><Counter icon="sentiment_very_dissatisfied" value={d.unhappy_complainers} label="Unhappy and complaining" series={d.series?.unhappy} note="QoE below 65 and at least one contact. The line: those who contacted us each month." href="/customers?below=1" /></div>
                <div className="col-3"><Counter icon="fiber_new" value={d.bad_starts} label="Bad starts" note={d.journeys ? 'New customers whose first three months went wrong (M10).' : 'New customers (under 90 days) below 65.'} href="/customers?preset=bad_start" /></div>
                <div className="col-3"><Counter icon="repeat" value={d.unresolved} label="Unresolved" series={d.series?.unresolved} note={`Same family again the next month. Repeat callers (3+ contacts of one family in a month): ${num(d.multi_complainers)}.`} /></div>
              </div>
              <div className="row g-3">
                <div className="col-4">
                  <div className="nv-box h-100">
                    <h2><span className="icon">category</span>Contacts by family</h2>
                    <HBars rows={d.by_family.map((r) => ({ key: r.family, label: FAMILY[r.family] || r.family, value: r.n, colour: FAMILY_COLOURS[r.family] }))} format={num} onPick={setFamily} active={family} />
                    <div className="caption mt-2">Click a family to follow it month by month. Family from the CRM label, or the contact-type model for technical contacts. “Not classified yet”: contacts with no label, until the contact-reason model labels them.</div>
                  </div>
                </div>
                <div className="col-4">
                  <div className="nv-box h-100">
                    <h2><span className="icon">fact_check</span>Are complaints real?</h2>
                    <Breakdown rows={['confirmed', 'not_confirmed', 'not_measurable'].map((k) => ({ key: k, label: CONFIRMED[k][0], tone: CONFIRMED[k][1], value: d.confirmed.find((r) => r.confirmed === k)?.n || 0 }))} />
                    <p className="mt-2 mb-0">{measurable ? <><strong style={{ fontSize: 22, letterSpacing: '-.02em' }}>{pct((100 * conf) / measurable, 0)}</strong> of the complaints we can check are confirmed by the customer's own measurements.</> : 'No measurable technical complaint.'}</p>
                    <div className="caption">{num(conf)} of {num(measurable)} checkable, out of {num(confirmedTotal)} technical contacts. Confirmed: the customer's QoE was below 65 around the contact date.</div>
                  </div>
                </div>
                <div className="col-4">
                  <div className="nv-box h-100">
                    <h2><span className="icon">support_agent</span>Contacts per 1,000</h2>
                    <HBars rows={[...d.per_1000].sort((a, b) => b.per_1000 - a.per_1000).map((r, i) => ({ label: r.product === 'maxbox' ? 'Maxbox' : 'Mobile', sub: `${num(r.contacts)} contacts · ${num(r.customers)} customers`, value: r.per_1000, colour: i === 0 ? 'var(--bar-ink)' : 'var(--bar-quiet)' }))} format={(v) => num(v)} labelWidth={190} />
                    <div className="caption mt-2">Contacts for every 1,000 customers of the product, so a big and a small customer base compare fairly.</div>
                  </div>
                </div>
              </div>
              {d.journeys && <Journeys j={d.journeys} />}
              <div className="nv-box mt-3">
                <h2><span className="icon">bar_chart</span>Contacts month by month
                  {family && <span className="nv-fchip ms-2"><span className="nv-dot" style={{ background: FAMILY_COLOURS[family] }} />{FAMILY[family]}<button type="button" aria-label="Show every family" onClick={() => setFamily(null)}><span className="icon">close</span></button></span>}
                </h2>
                {d.monthly.length ? <MonthlyBars rows={d.monthly} focus={family} onFocus={setFamily} /> : <p className="caption">No contact in scope.</p>}
              </div>
              <div className="caption mt-2">Complaint text is read only by the contact-reason model and is never shown here or sent to an LLM.</div>
            </>
          );
        }}
      </Async>
    </Layout>
  );
}
