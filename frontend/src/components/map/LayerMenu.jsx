import { useEffect, useId, useRef, useState } from 'react';

/**
 * The map's extra layers as a real menu (a native <select> opened the browser's grey system list):
 * grouped, one line per layer with its unit, the active one marked. Full description on hover.
 * Keyboard: Enter/Space/↓ opens, ↑↓ Home End move, Enter or the layer's number picks, Esc closes.
 * items: [{ id, label, hint, title, group }]
 */
export default function LayerMenu({ items, value, onPick, label = 'More layers' }) {
  const [open, setOpen] = useState(false);
  const [at, setAt] = useState(0);
  const root = useRef(null);
  const btn = useRef(null);
  const refs = useRef([]);
  const id = useId();
  const active = items.find((m) => m.id === value);
  const groups = [...new Set(items.map((m) => m.group))];
  const flat = groups.flatMap((g) => items.filter((m) => m.group === g));

  useEffect(() => {
    if (!open) return undefined;
    const away = (e) => { if (!root.current?.contains(e.target)) setOpen(false); };
    document.addEventListener('pointerdown', away);
    return () => document.removeEventListener('pointerdown', away);
  }, [open]);
  useEffect(() => { if (open) refs.current[at]?.focus(); }, [open, at]);

  const show = (i) => { setAt(i); setOpen(true); };
  const close = (focus = true) => { setOpen(false); if (focus) btn.current?.focus(); };
  const pick = (m) => { onPick(m.id); close(); };
  const onTrigger = (e) => {
    if (['ArrowDown', 'Enter', ' '].includes(e.key)) { e.preventDefault(); show(Math.max(0, flat.findIndex((m) => m.id === value))); }
    if (e.key === 'ArrowUp') { e.preventDefault(); show(flat.length - 1); }
  };
  const onMenu = (e) => {
    const n = flat.length;
    if (e.key === 'ArrowDown') { e.preventDefault(); setAt((i) => (i + 1) % n); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setAt((i) => (i - 1 + n) % n); }
    else if (e.key === 'Home') { e.preventDefault(); setAt(0); }
    else if (e.key === 'End') { e.preventDefault(); setAt(n - 1); }
    else if (e.key === 'Escape') { e.preventDefault(); close(); }
    else if (e.key === 'Tab') close(false);
    else if (/^[1-9]$/.test(e.key) && flat[Number(e.key) - 1]) { e.preventDefault(); pick(flat[Number(e.key) - 1]); }
  };

  let k = -1;
  return (
    <div className="nv-lmenu" ref={root}>
      <button ref={btn} type="button" className={`nv-lmenu-btn${active ? ' on' : ''}${open ? ' open' : ''}`}
        aria-haspopup="menu" aria-expanded={open} aria-controls={id} aria-label={active ? `${label}: ${active.label}` : label}
        onClick={() => (open ? close(false) : show(Math.max(0, flat.findIndex((m) => m.id === value))))} onKeyDown={onTrigger}>
        <span>{active ? active.label : 'More'}</span>
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" /></svg>
      </button>
      {open && (
        <div className="nv-lmenu-pop" id={id} role="menu" aria-label={label} onKeyDown={onMenu}>
          {groups.map((g) => (
            <div key={g} role="group" aria-label={g} className="nv-lmenu-grp">
              <div className="nv-lmenu-h" aria-hidden="true">{g}</div>
              {items.filter((m) => m.group === g).map((m) => {
                k += 1; const i = k;
                const on = m.id === value;
                return (
                  <button key={m.id} ref={(el) => { refs.current[i] = el; }} type="button" role="menuitemradio" aria-checked={on}
                    tabIndex={i === at ? 0 : -1} className="nv-lmenu-it"
                    title={m.title} onMouseEnter={() => setAt(i)} onClick={() => pick(m)}>
                    <span className="t">{m.label}</span>
                    <span className="h">{m.hint}</span>
                    <kbd aria-hidden="true">{i + 1}</kbd>
                  </button>
                );
              })}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
