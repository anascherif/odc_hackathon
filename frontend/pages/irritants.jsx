import Link from 'next/link';
import Layout from '@/components/layout/Layout';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { num, pct } from '@/lib/format';
import { Async } from '@/components/ui/States';
import HBars from '@/components/charts/HBars';

const FAMILY = { technical: 'Technical', commercial: 'Commercial', termination: 'Termination', billing: 'Billing' };
const CONFIRMED = { confirmed: ['Confirmed by measurement', '#50be87'], not_confirmed: ['Not confirmed', '#999'], not_measurable: ['Not measurable', '#ccc'] };

function Counter({ value, label, note, href }) {
  return (
    <div className="nv-box h-100 mb-0">
      <div style={{ fontSize: '2rem', fontWeight: 700 }} className="mono">{num(value)}</div>
      <strong>{label}</strong>
      <div className="caption mb-2">{note}</div>
      {href && <Link href={href}>See the list ›</Link>}
    </div>
  );
}

export default function Irritants() {
  const { filters } = useFilters();
  const q = useApi('/insights/complaints', filters);
  return (
    <Layout title="Irritants">
      <div className="nv-head">
        <div>
          <h1>What do customers complain about, and who stays silent?</h1>
          <div className="caption">Contacts over the last 3 months, linked to the measured experience of the same customer.</div>
        </div>
      </div>
      <Async q={q} lines={14}>
        {(d) => {
          const confirmedTotal = d.confirmed.reduce((s, r) => s + r.n, 0);
          const measurable = d.confirmed.filter((r) => r.confirmed === 'confirmed' || r.confirmed === 'not_confirmed').reduce((s, r) => s + r.n, 0);
          const conf = d.confirmed.find((r) => r.confirmed === 'confirmed')?.n || 0;
          return (
            <>
              <div className="row g-3 mb-3">
                <div className="col-3"><Counter value={d.silent_sufferers} label="Silent sufferers" note="QoE below 65, no contact in 3 months, high churn risk. They will not call: we call them." href="/customers?preset=silent" /></div>
                <div className="col-3"><Counter value={d.unhappy_complainers} label="Unhappy and complaining" note="QoE below 65 and at least one contact." href="/customers?below=1" /></div>
                <div className="col-3"><Counter value={d.bad_starts} label="Bad starts" note="New customers (under 90 days) below 65." href="/customers?preset=bad_start" /></div>
                <div className="col-3"><Counter value={d.multi_complainers} label="Repeat callers" note="3 or more contacts of the same family in one month." /></div>
              </div>
              <div className="row g-3">
                <div className="col-4">
                  <div className="nv-box h-100">
                    <h2>Contacts by family</h2>
                    <HBars rows={d.by_family.map((r) => ({ label: FAMILY[r.family] || r.family, value: r.n }))} format={num} />
                    <div className="caption mt-2">Family from the CRM label, or from the contact-reason model where the CRM has none.</div>
                  </div>
                </div>
                <div className="col-4">
                  <div className="nv-box h-100">
                    <h2>Are technical complaints real?</h2>
                    <HBars rows={d.confirmed.filter((r) => r.confirmed).map((r) => ({ label: CONFIRMED[r.confirmed]?.[0] || r.confirmed, value: r.n, colour: CONFIRMED[r.confirmed]?.[1] }))} format={num} />
                    <p className="mt-2 mb-0">{measurable ? <><strong>{pct((100 * conf) / measurable, 0)}</strong> of measurable technical complaints are confirmed by the customer's own measurements.</> : 'No measurable technical complaint.'}</p>
                    <div className="caption">{num(confirmedTotal)} technical contacts. Confirmed: the customer's QoE was below 65 around the contact date.</div>
                  </div>
                </div>
                <div className="col-4">
                  <div className="nv-box h-100">
                    <h2>Contacts per 1,000 customers</h2>
                    <HBars rows={d.per_1000.map((r) => ({ label: r.product === 'maxbox' ? 'Maxbox' : 'Mobile', value: r.per_1000 }))} format={(v) => num(v)} />
                    <div className="caption mt-2">{d.per_1000.map((r) => `${r.product}: ${num(r.contacts)} contacts, ${num(r.customers)} customers`).join(' · ')}</div>
                  </div>
                </div>
              </div>
              <div className="caption mt-2">Complaint text is read only by the contact-reason model and is never shown here or sent to an LLM.</div>
            </>
          );
        }}
      </Async>
    </Layout>
  );
}
