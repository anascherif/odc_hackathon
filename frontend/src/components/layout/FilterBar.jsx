import { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import { useFilters } from '@/state/filters';
import { VERDICTS } from '@/lib/format';
import Segmented from '@/components/fx/Segmented';
import { Bone } from '@/components/ui/Skeleton';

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

/**
 * Product is the one filter people switch all day: it is a switch. The others live behind "Filter" and
 * show up as chips only once set, so the bar says what is filtered instead of listing everything that could be.
 */
export default function FilterBar() {
  const { filters, setFilter, reset, active, meta } = useFilters();
  const m = meta && !meta.error ? meta : { products: [], offers: [], governorates: [] };
  const [open, setOpen] = useState(false);
  const box = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const away = (e) => { if (!box.current?.contains(e.target)) setOpen(false); };
    const esc = (e) => e.key === 'Escape' && setOpen(false);
    document.addEventListener('mousedown', away); window.addEventListener('keydown', esc);
    return () => { document.removeEventListener('mousedown', away); window.removeEventListener('keydown', esc); };
  }, [open]);

  const fields = [
    ['offer', 'Offer', m.offers.map((o) => [o, o])],
    ['gov', 'Governorate', m.governorates.map((g) => [g.id, g.name])],
    // "low usage" is a reading of the score, not a verdict stored on the customer: it cannot filter
    ['verdict', 'Verdict', Object.entries(VERDICTS).filter(([k]) => k !== 'low_usage').map(([k, v]) => [k, v.label])],
    ['state', 'Evaluation', [['measured', 'Measured'], ['partial', 'Partial']]],
    ['is_new', 'Tenure', [['true', 'New (< 90 days)'], ['false', 'Established']]],
    ...(m.segments?.length ? [['segment', 'Segment', m.segments.map((x) => [x.id, `${x.id.slice(0, 2)} ${x.name}`])]] : []),
  ];
  const chips = fields.filter(([k]) => filters[k]).map(([k, label, opts]) => [k, label, opts.find(([v]) => v === filters[k])?.[1] || filters[k]]);

  return (
    <div className="nv-filters">
      {!meta ? (
        // the period and the product lines arrive with the metadata: hold their place meanwhile
        <span className="sk-row" aria-busy="true" style={{ gap: 12 }}><Bone w={170} h={14} /><Bone w={196} h={30} r={8} /></span>
      ) : (
        <>
          {meta.period && <span className="period"><span className="icon">calendar_month</span>{meta.period}</span>}
          <Segmented size="sm" label="Product line" value={filters.product || ''} onChange={(v) => setFilter('product', v)}
            options={[['', 'All lines'], ...m.products.map((p) => [p.id, p.label])]} />
        </>
      )}
      <span className="sep" aria-hidden="true" />
      <AnimatePresence initial={false}>
        {chips.map(([k, label, text]) => (
          <motion.span key={k} className="nv-fchip" layout initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.9 }} transition={{ duration: 0.18 }}>
            <button type="button" className="lbl" onClick={() => setOpen(true)}><span className="k">{label}</span>{text}</button>
            <button type="button" aria-label={`Remove ${label}`} onClick={() => setFilter(k, '')}><span className="icon">close</span></button>
          </motion.span>
        ))}
      </AnimatePresence>
      <div className="nv-addfilter" ref={box}>
        <button type="button" className={`nv-ghost${open ? ' on' : ''}`} aria-expanded={open} onClick={() => setOpen((o) => !o)}>
          <span className="icon">add</span>{chips.length ? 'Filter' : 'Add filter'}
        </button>
        <AnimatePresence>
          {open && (
            <motion.div className="nv-pop" role="dialog" aria-label="Filters" initial={{ opacity: 0, y: -6, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -4, scale: 0.98 }} transition={{ duration: 0.16, ease: [0.22, 1, 0.36, 1] }}>
              {fields.map(([k, label, opts]) => <Select key={k} id={`f-${k}`} label={label} value={filters[k]} onChange={(v) => setFilter(k, v)} options={opts} />)}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
      {active > 0 && <button type="button" className="nv-ghost ms-auto" onClick={reset}><span className="icon">filter_alt_off</span>Clear all</button>}
    </div>
  );
}
