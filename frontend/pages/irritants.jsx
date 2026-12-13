import { useState } from 'react';
import Link from 'next/link';
import Layout from '@/components/layout/Layout';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { num, pct } from '@/lib/format';
import { Async } from '@/components/ui/States';
import HBars from '@/components/charts/HBars';
import Ticker from '@/components/fx/Ticker';
import MonthlyBars, { FAMILY_COLOURS } from '@/components/charts/MonthlyBars';

const FAMILY = { technical: 'Technical', commercial: 'Commercial', termination: 'Termination', billing: 'Billing' };
const CONFIRMED = { confirmed: ['Confirmed', '#32c832'], not_confirmed: ['Not confirmed', '#cd3c14'], not_measurable: ['Not measurable', '#5d6370'] };

function Counter({ value, label, note, href, icon, extra }) {
  return (
    <div className="nv-stat">
      <div className="top"><span>{label}</span><span className="icon">{icon}</span></div>
      <div className="big"><Ticker value={value} />{extra}</div>
      <div className="sub caption">{note}</div>
      {href && <Link href={href}>See the list<span className="icon">chevron_right</span></Link>}
    </div>
  );
}

export default function Irritants() {
  const { filters } = useFilters();
  const q = useApi('/insights/complaints', filters);
  const [family, setFamily] = useState(null); // one family followed across the bars and the months
  return (
    <Layout title="Irritants">
      <Async q={q} lines={14}>
        {(d) => {
          const confirmedTotal = d.confirmed.reduce((s, r) => s + r.n, 0);
          const measurable = d.confirmed.filter((r) => r.confirmed === 'confirmed' || r.confirmed === 'not_confirmed').reduce((s, r) => s + r.n, 0);
          const conf = d.confirmed.find((r) => r.confirmed === 'confirmed')?.n || 0;
          return (
            <>
              <div className="row g-3 mb-3">
                <div className="col-3"><Counter icon="volume_off" value={d.silent_sufferers} label="Silent sufferers" note="QoE below 65, no contact in 3 months, high churn risk. They will not call: we call them." href="/customers?preset=silent" /></div>
                <div className="col-3"><Counter icon="sentiment_very_dissatisfied" value={d.unhappy_complainers} label="Unhappy and complaining" note="QoE below 65 and at least one contact." href="/customers?below=1" /></div>
                <div className="col-3"><Counter icon="fiber_new" value={d.bad_starts} label="Bad starts" note="New customers (under 90 days) below 65." href="/customers?preset=bad_start" /></div>
                <div className="col-3"><Counter icon="repeat" value={d.unresolved} label="Unresolved" note={`Same family again the next month. Repeat callers (3+ contacts of one family in a month): ${num(d.multi_complainers)}.`} /></div>
              </div>
              <div className="row g-3">
                <div className="col-4">
                  <div className="nv-box h-100">
                    <h2><span className="icon">category</span>Contacts by family</h2>
                    <HBars rows={d.by_family.map((r) => ({ key: r.family, label: FAMILY[r.family] || r.family, value: r.n, colour: FAMILY_COLOURS[r.family] }))} format={num} onPick={setFamily} active={family} />
                    <div className="caption mt-2">Click a family to follow it month by month. Family from the CRM label, or from the contact-reason model where the CRM has none.</div>
                  </div>
                </div>
                <div className="col-4">
                  <div className="nv-box h-100">
                    <h2><span className="icon">fact_check</span>Are complaints real?</h2>
                    <HBars rows={d.confirmed.filter((r) => r.confirmed).map((r) => ({ label: CONFIRMED[r.confirmed]?.[0] || r.confirmed, value: r.n, colour: CONFIRMED[r.confirmed]?.[1] }))} format={num} />
                    <p className="mt-2 mb-0">{measurable ? <><strong style={{ fontSize: 22, letterSpacing: '-.02em' }}>{pct((100 * conf) / measurable, 0)}</strong> of measurable technical complaints are confirmed by the customer's own measurements.</> : 'No measurable technical complaint.'}</p>
                    <div className="caption">{num(confirmedTotal)} technical contacts. Confirmed: the customer's QoE was below 65 around the contact date.</div>
                  </div>
                </div>
                <div className="col-4">
                  <div className="nv-box h-100">
                    <h2><span className="icon">support_agent</span>Contacts per 1,000</h2>
                    <HBars rows={d.per_1000.map((r) => ({ label: r.product === 'maxbox' ? 'Maxbox' : 'Mobile', value: r.per_1000 }))} format={(v) => num(v)} />
                    <div className="caption mt-2">{d.per_1000.map((r) => `${r.product}: ${num(r.contacts)} contacts, ${num(r.customers)} customers`).join(' · ')}</div>
                  </div>
                </div>
              </div>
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
