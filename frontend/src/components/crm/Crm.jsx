/* Building blocks ported from the Sales CRM (kargulstudio/sales-crm, MIT): same markup, sizes and motion,
   rewritten without Tailwind or Radix so they live in this app's CSS (src/styles/crm.css). */
import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';

/** One of the CRM's Figma icons, drawn in the current text colour (CSS mask). */
export function Icon({ name, size = 12, className = '', style }) {
  return <span aria-hidden="true" className={`crm-ic ${className}`} style={{ '--u': `url(/img/crm/${name}.svg)`, '--s': `${size}px`, ...style }} />;
}

const AVATARS = 10;
const hash = (x) => { let h = 0; for (const ch of String(x || '')) h = (h * 31 + ch.charCodeAt(0)) >>> 0; return h; };
/** A stable cartoon avatar per customer reference, so a customer keeps the same face across pages. */
export function avatarFor(ref) {
  return `/img/avatars/avatar-${(hash(ref) % AVATARS) + 1}.webp`;
}
/** The face of whoever on the owning team picks this customer up: varies from customer to customer, never the customer's own face. */
export function ownerAvatar(team, ref) {
  let i = hash(`${team}|${ref}`) % AVATARS;
  if (i === hash(ref) % AVATARS) i = (i + 1) % AVATARS;
  return `/img/avatars/avatar-${i + 1}.webp`;
}

export function Avatar({ src, size = 20, className = '' }) {
  return <img className={`crm-avatar ${className}`} src={src} alt="" width={size} height={size} style={{ width: size, height: size }} />;
}

export function Tag({ tone = 'neutral', size = 'md', title, children }) {
  return <span className={`crm-tag t-${tone}${size === 'sm' ? ' sm' : ''}`} title={title}>{children}</span>;
}

function autoTone(i, filled) {
  const red = Math.floor(filled / 3);
  const amber = Math.ceil(filled / 3);
  if (i < red) return 'danger';
  if (i < red + amber) return 'warning';
  return 'success';
}

/** The CRM's segmented meter: filled segments red, then amber, then green (or one tone). */
export function SegmentBar({ percent, segments = 17, tone = 'auto', className = '', label }) {
  const p = Math.max(0, Math.min(100, Number(percent) || 0));
  const filled = Math.round((p / 100) * segments);
  return (
    <span role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(p)} aria-label={label} className={`crm-seg ${className}`}>
      {Array.from({ length: segments }, (_, i) => (
        <span key={i} style={{ '--i': i }} className={i < filled ? `on ${tone === 'auto' ? autoTone(i, filled) : tone}` : ''} />
      ))}
    </span>
  );
}

/** Bars month by month, 0–100 mapped to 1–14 px. Bright when the month is at or above 65, dim below, a dot when not measured. */
export function Sparkline({ values, height = 14, title }) {
  if (!values?.length) return <span className="crm-spark empty" style={{ height }} title="No monthly history">—</span>;
  return (
    <span className="crm-spark" style={{ height }} role="img" aria-label={title} title={title}>
      {values.map((v, i) => (
        <span key={i} style={{ height: v == null ? 1 : Math.max(1, Math.round((v / 100) * height)), '--i': i }}
          className={v == null ? 'na' : v >= 65 ? 'hi' : 'lo'} />
      ))}
    </span>
  );
}

export function Checkbox({ checked, onChange, label }) {
  const state = checked === 'indeterminate' ? 'indeterminate' : checked ? 'checked' : 'unchecked';
  return (
    <button type="button" role="checkbox" aria-checked={checked === 'indeterminate' ? 'mixed' : !!checked} aria-label={label}
      data-state={state} className="crm-check" onClick={(e) => { e.stopPropagation(); onChange?.(); }}>
      <Icon name={state === 'checked' ? 'check-square' : state === 'indeterminate' ? 'minus-square' : 'square'} size={16} />
    </button>
  );
}

function useOutside(open, close, refs) {
  useEffect(() => {
    if (!open) return undefined;
    const onDown = (e) => { if (!refs.some((r) => r.current?.contains(e.target))) close(); };
    const onKey = (e) => { if (e.key === 'Escape') { e.stopPropagation(); close(); } };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey, true);
    return () => { document.removeEventListener('mousedown', onDown); document.removeEventListener('keydown', onKey, true); };
  }, [open]); // eslint-disable-line react-hooks/exhaustive-deps
}

/** "Sort by | Money at risk ⌄": the CRM's two-part pill with a radio menu (green dot on the current choice). */
export function FilterMenu({ label, value, options, onChange, align = 'start' }) {
  const [open, setOpen] = useState(false);
  const btn = useRef(null);
  const menu = useRef(null);
  useOutside(open, () => setOpen(false), [btn, menu]);
  const current = options.find((o) => o[0] === value);
  return (
    <span className="crm-menuwrap">
      <button ref={btn} type="button" className="crm-btn secondary crm-filter" data-state={open ? 'open' : 'closed'} aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        {label && <><span className="lbl">{label}</span><span className="sep" aria-hidden="true" /></>}
        <span className="val">{current ? current[1] : value}<Icon name="chevron-down" className="chev" /></span>
      </button>
      {open && (
        <div ref={menu} role="menu" className={`crm-menu ${align}`}>
          {label && <div className="crm-menu-label">{label}</div>}
          {options.map(([k, l, hint]) => (
            <button key={k} type="button" role="menuitemradio" aria-checked={k === value} className="crm-menu-item" title={hint}
              onClick={() => { setOpen(false); onChange(k); }}>
              <span className="dot" aria-hidden="true">{k === value && <i />}</span>{l}
            </button>
          ))}
        </div>
      )}
    </span>
  );
}

/** A secondary pill that opens a small panel (used for the "how is this ranked" note). */
export function PopoverButton({ label, icon, children, align = 'end' }) {
  const [open, setOpen] = useState(false);
  const btn = useRef(null);
  const panel = useRef(null);
  useOutside(open, () => setOpen(false), [btn, panel]);
  return (
    <span className="crm-menuwrap">
      <button ref={btn} type="button" className="crm-btn secondary sm" data-state={open ? 'open' : 'closed'} aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        {icon}{label}
      </button>
      {open && <div ref={panel} className={`crm-menu crm-pop ${align}`}>{children}</div>}
    </span>
  );
}

const DIGITS = '0123456789';
/** Digits roll to their new value (the CRM's SlidingNumber), separators stay put. */
export function SlidingNumber({ value }) {
  const text = Number.isFinite(value) ? Math.round(value).toLocaleString('en-US') : '—';
  return (
    <span className="crm-slide" aria-label={text}>
      {[...text].map((ch, i) => (DIGITS.includes(ch)
        ? <span key={text.length - i} className="d" aria-hidden="true"><span style={{ transform: `translateY(-${Number(ch) * 10}%)` }}>{DIGITS.split('').map((x) => <span key={x}>{x}</span>)}</span></span>
        : <span key={`s${text.length - i}`} aria-hidden="true">{ch}</span>))}
    </span>
  );
}

/** Right-hand sheet over a blurred backdrop, sliding in and out like the CRM's company detail. */
export function Sheet({ open, onClose, title, icon = 'building', footer, children, labelledBy = 'crm-sheet-title' }) {
  const [shown, setShown] = useState(open);
  const [state, setState] = useState(open ? 'open' : 'closed');
  const panel = useRef(null);
  useEffect(() => {
    if (open) { setShown(true); requestAnimationFrame(() => setState('open')); return undefined; }
    setState('closed');
    const t = setTimeout(() => setShown(false), 250);
    return () => clearTimeout(t);
  }, [open]);
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => { if (e.key === 'Escape' && !document.querySelector('.nv-backdrop')) onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);
  if (!shown || typeof document === 'undefined') return null;
  return createPortal(
    <div className="crm crm-sheetroot" data-state={state}>
      <div className="crm-overlay" onClick={onClose} aria-hidden="true" />
      <section ref={panel} className="crm-sheet" role="dialog" aria-modal="true" aria-labelledby={labelledBy}>
        <header className="crm-sheet-head">
          <span className="t"><Icon name={icon} size={14} className="soft" /><h2 id={labelledBy}>{title}</h2></span>
          <button type="button" className="crm-btn ghost icon-sm" aria-label="Close details" onClick={onClose}><Icon name="x" size={16} /></button>
        </header>
        <div className="crm-sheet-body">{children}</div>
        {footer && <footer className="crm-sheet-foot">{footer}</footer>}
      </section>
    </div>,
    document.body,
  );
}

export function Section({ title, action, children, className = '' }) {
  return (
    <section className={`crm-section ${className}`}>
      <div className="crm-section-head"><h4>{title}</h4>{action}</div>
      {children}
    </section>
  );
}
