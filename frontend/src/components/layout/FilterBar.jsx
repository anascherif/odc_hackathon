import { useFilters } from '@/state/filters';
import { VERDICTS } from '@/lib/format';

function Select({ id, label, value, onChange, options }) {
  return (
    <div className={`nv-select${value ? ' on' : ''}`}>
      <label htmlFor={id}>{label}</label>
      <select id={id} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">All</option>
        {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
    </div>
  );
}

export default function FilterBar() {
  const { filters, setFilter, reset, active, meta } = useFilters();
  const m = meta && !meta.error ? meta : { products: [], offers: [], governorates: [] };
  return (
    <div className="nv-filters">
      {meta?.period && <span className="period"><span className="icon">calendar_month</span>{meta.period}</span>}
      <Select id="f-product" label="Product" value={filters.product} onChange={(v) => setFilter('product', v)} options={m.products.map((p) => [p.id, p.label])} />
      <Select id="f-offer" label="Offer" value={filters.offer} onChange={(v) => setFilter('offer', v)} options={m.offers.map((o) => [o, o])} />
      <Select id="f-gov" label="Governorate" value={filters.gov} onChange={(v) => setFilter('gov', v)} options={m.governorates.map((g) => [g.id, g.name])} />
      <Select id="f-verdict" label="Verdict" value={filters.verdict} onChange={(v) => setFilter('verdict', v)} options={Object.entries(VERDICTS).filter(([k]) => k !== 'low_usage').map(([k, v]) => [k, v.label])} />
      <Select id="f-state" label="Evaluation" value={filters.state} onChange={(v) => setFilter('state', v)} options={[['measured', 'Measured'], ['partial', 'Partial']]} />
      {m.segments?.length > 0 && <Select id="f-seg" label="Segment" value={filters.segment} onChange={(v) => setFilter('segment', v)} options={m.segments.map((s) => [s.id, `${s.id.slice(0, 2)} ${s.name}`])} />}
      <Select id="f-new" label="Tenure" value={filters.is_new} onChange={(v) => setFilter('is_new', v)} options={[['true', 'New (< 90 days)'], ['false', 'Established']]} />
      {active > 0 && <button type="button" className="btn btn-link btn-sm ms-1" onClick={reset}><span className="icon">filter_alt_off</span>Clear ({active})</button>}
    </div>
  );
}
