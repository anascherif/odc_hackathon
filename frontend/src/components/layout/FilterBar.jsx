import { useStore } from '../../state/store'

function Select({ id, label, value, onChange, options, allLabel = 'All', disabled }) {
  return (
    <div className="nv-filter">
      <label htmlFor={id}>{label}</label>
      <select id={id} className="form-select form-select-sm" value={value ?? 'all'} onChange={(e) => onChange(e.target.value)} disabled={disabled}>
        {allLabel ? <option value="all">{allLabel}</option> : null}
        {options.map((o) => (
          <option key={o.id} value={o.id}>{o.label}</option>
        ))}
      </select>
    </div>
  )
}

const PERIOD_TYPES = [
  { id: 'day', label: 'Day' },
  { id: 'week', label: 'Week' },
  { id: 'month', label: 'Month' },
]

export default function FilterBar() {
  const { state, actions } = useStore()
  const { meta, filters } = state
  if (!meta) return <div className="nv-filterbar" aria-busy="true" />

  const periodsOfType = (meta.periods[filters.periodType] || []).map((p) => ({ id: p, label: p }))
  const offers = meta.offers.filter((o) => filters.product === 'all' || o.product === filters.product)
  const usages = meta.usages.filter((u) => filters.product === 'all' || u.products.includes(filters.product))

  return (
    <div className="nv-filterbar" role="region" aria-label="Filters">
      <div className="nv-filter">
        <span className="nv-filter-label" id="nv-period-type">Period</span>
        <div className="btn-group btn-group-sm" role="group" aria-labelledby="nv-period-type">
          {PERIOD_TYPES.map((p) => {
            const available = (meta.periods[p.id] || []).length > 0
            return (
              <button
                key={p.id}
                type="button"
                className={`btn ${filters.periodType === p.id ? 'btn-dark' : 'btn-outline-secondary'}`}
                onClick={() => actions.setFilters({ periodType: p.id })}
                disabled={!available}
                title={available ? undefined : 'No data at this grain yet'}
              >
                {p.label}
              </button>
            )
          })}
        </div>
      </div>
      <Select id="f-period" label="" value={filters.period} onChange={(v) => actions.setFilters({ period: v })} options={periodsOfType} allLabel={null} />
      <Select id="f-product" label="Product" value={filters.product} onChange={(v) => actions.setFilters({ product: v })} options={meta.products} />
      <Select id="f-offer" label="Offer" value={filters.offer} onChange={(v) => actions.setFilters({ offer: v })} options={offers} />
      <Select id="f-segment" label="Segment" value={filters.segment} onChange={(v) => actions.setFilters({ segment: v })} options={meta.segments} />
      <Select id="f-usage" label="Usage" value={filters.usage} onChange={(v) => actions.setFilters({ usage: v })} options={usages} />
      <Select id="f-gov" label="Governorate" value={filters.gov} onChange={(v) => actions.setFilters({ gov: v })} options={meta.governorates} />
      <button type="button" className="btn btn-sm btn-link nv-reset" onClick={actions.resetFilters}>Reset</button>
    </div>
  )
}
