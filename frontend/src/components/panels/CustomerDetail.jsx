import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { VERDICTS, grid, isNum } from '@/lib/format';
import { Async } from '@/components/ui/States';
import { PanelSkeleton } from '@/components/ui/Skeleton';
import ActionDialog from '@/components/ui/ActionDialog';
import { Avatar, Icon, Section, SegmentBar, Sheet, Sparkline, Tag, avatarFor, ownerAvatar } from '@/components/crm/Crm';
import { FAMILY, customerTags, money, segmentName } from '@/components/crm/customer';

const USAGES = {
  mobile: [['voice', 'Voice', 'call', 30], ['data', 'Data', 'swap_vert', 50], ['video', 'Video', 'smart_display', 20]],
  maxbox: [['access', 'Access', 'router', 40], ['data', 'Data', 'swap_vert', 40], ['video', 'Video', 'smart_display', 20]],
};
// Readable names for the churn model's inputs (M2). Unknown ones fall back to the raw name.
const FEATURES = {
  flag_facturation: 'Billing issue flag', data_vs_max6: 'Data use vs its 6-month peak', life_time: 'Months as a customer',
  total_usage_data: 'Data volume', contract_status: 'Contract status', total_in: 'Incoming traffic', total_in_mean6: 'Incoming traffic, 6-month mean',
  incoming_contacts: 'Contacts to customer care', total_usage_data_ratio3: 'Data use vs 3 months before', total_contacts: 'All contacts', flag_30: '30-day inactivity flag', at_risk: 'At-risk line',
};
// QoE parameters (M3), 0 to 100, by the usage they belong to
const QOE_DIMS = {
  data: [['data_throughput', 'Data speed'], ['data_latency', 'Data latency'], ['data_reliability', 'Data reliability'], ['data_continuity', '4G continuity']],
  video: [['video_throughput', 'Video speed'], ['video_no_stall', 'Video without stalls']],
  voice: [['voice_setup', 'Call setup success'], ['voice_delay', 'Call setup time'], ['voice_no_drop', 'Calls not dropped']],
  access: [['access_availability', 'Box availability'], ['access_stability', 'Box stability']],
};
// Weights of each parameter inside its usage score (config/ai/thresholds.yaml, the ones the pipeline used).
// Video reliability and latency are in the video score but not stored per customer: their share is what is left.
const QOE_W = {
  data: { data_throughput: 35, data_latency: 25, data_reliability: 25, data_continuity: 15 },
  video: { video_throughput: 55, video_no_stall: 10 },
  voice: { voice_setup: 43, voice_delay: 21, voice_no_drop: 36 },
  access: { access_availability: 40, access_stability: 30, data_throughput: 30 },
};
const QOE_LABEL = { ...Object.fromEntries(Object.values(QOE_DIMS).flat()), video_rest: 'Video reliability and latency' };

/** QoE points each parameter costs: usage share × its share of the usage's lost points. The parts add up to 100 − QoE. */
function qoeLosses(c) {
  const usages = USAGES[c.product === 'maxbox' ? 'maxbox' : 'mobile'].filter(([u]) => isNum(c[`qoe_${u}`]));
  const W = usages.reduce((t, u) => t + u[3], 0);
  const lost = {};
  const add = (k, v) => { if (v > 0.05) lost[k] = (lost[k] || 0) + v; };
  for (const [u, , , uw] of usages) {
    const gap = (uw / W) * (100 - c[`qoe_${u}`]);
    const ps = Object.entries(QOE_W[u]).filter(([k]) => isNum(c[k]));
    if (u === 'video') {
      let known = 0;
      for (const [k, w] of ps) { const v = (uw / W) * (w / 100) * (100 - c[k]); add(k, v); known += v; }
      add('video_rest', gap - known);
    } else {
      const raw = ps.map(([k, w]) => [k, w * (100 - c[k])]);
      const tot = raw.reduce((t, x) => t + x[1], 0);
      if (tot > 0) for (const [k, r] of raw) add(k, gap * (r / tot));
    }
  }
  return Object.entries(lost).sort((a, b) => b[1] - a[1]);
}

const MONTH = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const STAGE_TONES = ['danger', 'warning', 'success'];
const r0 = (v) => (isNum(v) ? Math.round(v) : 'n.e.');

/** The CRM's "Pipeline health": one big figure, a caption, three segmented bars. */
function ScoreHealth({ c }) {
  return (
    <div className="crm-stages">
      <div className="crm-col">
        <span className="crm-big">{r0(c.global)}</span>
        <span className="crm-cap">{c.state === 'partial' ? 'Partial score: QoE not measured' : `${grid(c.global).label} · 0.4 × behaviour + 0.2 × QoS + 0.4 × QoE`}</span>
      </div>
      <div className="crm-stages">
        {c.parts.map((p, i) => (
          <div key={p.key} className="crm-stage">
            <div className="lr"><span>{p.label}</span><span>{r0(p.score)}</span></div>
            <SegmentBar percent={isNum(p.score) ? p.score : 0} segments={63} tone={STAGE_TONES[i]} label={`${p.label} out of 100`} />
          </div>
        ))}
      </div>
    </div>
  );
}

function Tiles({ items }) {
  return (
    <div className="crm-stats">
      {items.map(([icon, label, value]) => (
        <div key={label} className="crm-stat"><span className="k"><Icon name={icon} />{label}</span><span className="v">{value}</span></div>
      ))}
    </div>
  );
}

/** The CRM's "Activity trend": the behaviour score month by month, then the contacts by family. */
function Activity({ c }) {
  const t = c.trend || [];
  const last = [...t].reverse().find((v) => v != null);
  const brk = c.break_month ? `${MONTH[Number(String(c.break_month).slice(4)) - 1]}` : null;
  const fam = (f) => c.complaints.filter((k) => f.includes(k.family)).length;
  return (
    <div className="crm-stages">
      <div className="crm-col" style={{ gap: 4 }}>
        <div className="crm-trendnum"><span>{r0(last ?? c.behaviour)}</span><Sparkline values={t} height={22} title="Behaviour score each month, January to November" /></div>
        <span className="crm-cap">{c.trajectory ? `Usage ${c.trajectory}` : 'Behaviour score each month, January to November'}{brk ? `, pattern broke in ${brk}` : ''}</span>
      </div>
      <Tiles items={[
        ['cursor-click', 'Contacts', c.complaints.length],
        ['phone-call', 'Technical', fam(['technical', 'technique'])],
        ['mail-03', 'Commercial', fam(['commercial', 'commerciale', 'cancellation', 'resiliation'])],
        ['detail-calendar', 'Not classified', fam(['unclassified', 'untyped', 'other', 'autre'])],
      ]} />
    </div>
  );
}

function Experience({ c }) {
  const usages = USAGES[c.product === 'maxbox' ? 'maxbox' : 'mobile'];
  return (
    <Tiles items={[
      ...usages.map(([k, l]) => ['star-filled', `${l} QoE`, r0(c[`qoe_${k}`])]),
      ['bar-chart-10', 'Promise gap', isNum(c.promise_gap) ? `${Math.round(c.promise_gap * 100)}%` : 'n.e.'],
    ]} />
  );
}

/** The CRM's score cards: title, description, a footer with who and when on the left and the verdict on the right. */
function Card({ title, text, who, when, right, customer }) {
  return (
    <article className="crm-card">
      <div className="crm-col" style={{ gap: 8 }}><h3>{title}</h3><p>{text}</p></div>
      <div className="foot">
        <span className="l">{who && <span><Avatar src={ownerAvatar(who, customer)} size={12} />{who}</span>}{when && <span className="soft"><Icon name="clock" />{when}</span>}</span>
        {right && <span>{right}</span>}
      </div>
    </article>
  );
}

function Cards({ c, segments }) {
  const v = c.verdict ? VERDICTS[c.verdict] || VERDICTS.undetermined : null;
  const nc = c.next_contact;
  const pct = (x) => `${Math.round(x * 100)} %`;
  const losses = isNum(c.qoe) ? qoeLosses(c) : [];
  const seg = segments?.find((x) => x.id === c.segment);
  const p = c.priority;
  const reasons = c.churn_reasons || [];
  return (
    <div className="crm-cards">
      {v && <Card title={c.verdict === 'undetermined' ? 'Cause not settled yet' : `Probable ${v.label.toLowerCase()} problem`} text={c.evidence.lines.join(' ')}
        customer={c.customer_ref} who={v.owner === '—' ? 'Nobody yet' : v.owner} when="Probable, not proven" right={c.action || 'No action proposed'} />}
      <Card title={`${money(p.p_tnd)} TND at risk`} text={`${money(p.value_12m)} TND a year × ${isNum(c.churn_p) ? Math.round(c.churn_p * 100) : '—'} % chance to leave × (1 + gravity ${p.gravity}).`}
        when={c.value_is_assumed ? 'Assumed price' : 'Over 12 months'} right={`Churn risk ${isNum(c.churn_p) ? Math.round(c.churn_p * 100) : '—'} %`} />
      {nc && (nc.likely || isNum(nc.technical_risk)) && <Card title={nc.likely ? `Likely reason for the next contact: ${(FAMILY[nc.likely] || nc.likely).toLowerCase()}` : 'No contact on record'}
        text={[
          nc.past.length ? `Past contacts: ${nc.past.map((x) => `${x.n} ${(FAMILY[x.family] || x.family).toLowerCase()}${x.predicted ? ` (${x.predicted} predicted by T2)` : ''}`).join(', ')}.` : 'No classified contact yet.',
          isNum(nc.technical_risk) ? `Customers in segment ${String(nc.segment).slice(0, 2)} have a ${pct(nc.technical_risk)} chance of a technical contact next month.` : '',
        ].join(' ')}
        when={nc.past.length ? 'From past contacts' : 'From the segment model'} right={isNum(nc.technical_risk) ? `Technical ${pct(nc.technical_risk)}` : null} />}
      {losses.length > 0 && <Card title="What pulls the QoE down"
        text={`${losses.slice(0, 3).map(([k, v]) => `${QOE_LABEL[k]} −${r0(v)}${isNum(c[k]) ? ` (scores ${r0(c[k])})` : ''}`).join(' · ')}. The QoE loses ${r0(100 - c.qoe)} points in all.`}
        when="QoE points lost, by the score's weights" right={`QoE ${r0(c.qoe)}`} />}
      {seg && <Card title={segmentName(c.segment)} text={seg.who} when={`${c.segment.slice(0, 2)} of S1 to S8`} right={seg.action} />}
      {reasons.length > 0 && <Card title="Why the churn model flags this line" text={reasons.map((r) => `${FEATURES[r.feature] || r.feature.replace(/_/g, ' ')} +${r.push.toFixed(2)}`).join(' · ')}
        when="What the model reacts to, not a cause" />}
      {c.bad_start && c.bad_start_reasons && <Card title="Bad start" text={c.bad_start_reasons.split(';').map((x) => x.trim()).join(' · ')} when={`${c.life_time} months as a customer`} right="Onboarding follow-up" />}
    </div>
  );
}

/** The customer view as the CRM's "Companies Detail" sheet, on this customer's own scores and history. */
export default function CustomerDetail({ customerRef, onClose, onToast }) {
  const [shownRef, setShownRef] = useState(customerRef);
  useEffect(() => { if (customerRef) setShownRef(customerRef); }, [customerRef]);
  const q = useApi(shownRef ? `/customers/${encodeURIComponent(shownRef)}` : null);
  const { meta } = useFilters();
  const [dialog, setDialog] = useState(false);
  const c = q.data;

  return (
    <Sheet open={!!customerRef} onClose={onClose} title="Customer detail" icon="users"
      footer={(
        <>
          <Link href="/trust" className="crm-btn link">How is a score made?</Link>
          <span className="btns">
            <button type="button" className="crm-btn secondary sm" onClick={onClose}>Close</button>
            <button type="button" className="crm-btn primary" disabled={!c} onClick={() => setDialog(true)}><Icon name="plus" />Create action</button>
          </span>
        </>
      )}>
      <Async q={q} skeleton={<div style={{ padding: 20 }}><PanelSkeleton tiles={3} kind="customer" /></div>}>
        {(d) => (
          <div key={d.customer_ref}>
            <div className="crm-hero">
              <span className="logo"><img src={avatarFor(d.customer_ref)} alt="" /></span>
              <div style={{ minWidth: 0 }}>
                <h2>{d.customer_ref}</h2>
                <div className="crm-tags">{customerTags(d).map(([t, tn, title]) => <Tag key={t} tone={tn} size="sm" title={title}>{t}</Tag>)}</div>
              </div>
            </div>

            <Section title="Account summary">
              <div className="crm-summary">
                {d.token && <span title="Customer token of the lot (pseudonym)"><Icon name="mail-04" className="soft" /><span className="mono">{d.token}</span></span>}
                <span><Icon name="clock" className="soft" />{d.life_time} months</span>
                <span><Icon name="building" className="soft" />{d.ville}, {d.gouvernorat} · {d.home_site}</span>
                {d.device_model && <span><Icon name="phone" className="soft" />{d.device_model}</span>}
              </div>
            </Section>
            <Section title="Score health"><ScoreHealth c={d} /></Section>
            {d.qoe != null && <Section title="Experience by usage"><Experience c={d} /></Section>}
            <Section title="Activity trend"><Activity c={d} /></Section>
            <Section title="Score card" className="flat"><Cards c={d} segments={meta?.segments} /></Section>
          </div>
        )}
      </Async>
      {dialog && c && (
        <ActionDialog kind="customer" target={c.customer_ref} title={c.action} owner={c.owner}
          detail={{ verdict: c.verdict, score: Math.round(c.global ?? 0), priority_tnd: c.priority.p_tnd }}
          onClose={() => setDialog(false)} onDone={(r) => onToast?.(`Action #${r.id} created, to validate`)} />
      )}
    </Sheet>
  );
}
