import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { api } from '@/lib/api';
import { useFilters } from '@/state/filters';
import { num } from '@/lib/format';

const FILTER_NAMES = { product: 'Product', gov: 'Governorate', deleg: 'Delegation', site: 'Site', offer: 'Offer', verdict: 'Verdict', state: 'Evaluation', is_new: 'New customer', preset: 'List' };

/** Wrap a figure: a click opens its proof card (what it counts, source, filters, rows). */
export default function Proof({ metric, scope = {}, children, block = false }) {
  const { filters, meta } = useFilters();
  const nameOf = (k, v) => (k === 'gov' ? meta?.governorates?.find((g) => g.id === v)?.name || v : v);
  const btn = useRef(null);
  const [pos, setPos] = useState(null);
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const open = (e) => {
    e.stopPropagation();
    if (pos) { setPos(null); return; }
    const r = btn.current.getBoundingClientRect();
    const left = Math.min(window.innerWidth - 356, Math.max(12, r.left));
    const below = r.bottom + 8 + 300 < window.innerHeight;
    setPos({ left, top: below ? r.bottom + 8 : undefined, bottom: below ? undefined : window.innerHeight - r.top + 8 });
    setData(null); setError(null);
    api.get(`/proof/${metric}`, { ...filters, ...scope }).then(setData).catch(setError);
  };

  useEffect(() => {
    if (!pos) return undefined;
    const close = (e) => { if (!e.target.closest?.('.nv-proof')) setPos(null); };
    const esc = (e) => { if (e.key === 'Escape') setPos(null); };
    const t = setTimeout(() => document.addEventListener('click', close), 0);
    window.addEventListener('keydown', esc);
    window.addEventListener('scroll', close, true);
    return () => { clearTimeout(t); document.removeEventListener('click', close); window.removeEventListener('keydown', esc); window.removeEventListener('scroll', close, true); };
  }, [pos]);

  const Tag = block ? 'div' : 'span';
  return (
    <>
      <Tag ref={btn} className={`nv-proofable${pos ? ' on' : ''}`} role="button" tabIndex={0} title="How is this computed?"
        onClick={open} onKeyDown={(e) => { if (e.key === 'Enter') open(e); }}>
        {children}
      </Tag>
      {pos && createPortal(
        <div className="nv-proof" style={pos} role="dialog" aria-label="Proof card">
          <div className="nv-proof-head"><span className="icon">verified</span>Proof card</div>
          {error && <div className="caption" style={{ color: 'var(--bad)' }}>Could not load the proof.</div>}
          {!data && !error && <div className="caption">Loading…</div>}
          {data && (
            <>
              <div className="nv-proof-title">{data.label}</div>
              <div className="nv-proof-value">{data.unit === 'TND' ? `${num(data.value)} TND` : `${data.value ?? 'n.e.'}${data.unit === '%' ? ' %' : data.unit}`}</div>
              <dl>
                <dt>Formula</dt><dd><code>{data.formula}</code></dd>
                <dt>Source</dt><dd>{data.source}</dd>
                <dt>Rows</dt><dd>{num(data.rows)} customers counted</dd>
                <dt>Filters</dt><dd>{Object.keys(data.filters).length ? Object.entries(data.filters).map(([k, v]) => `${FILTER_NAMES[k] || k}: ${nameOf(k, v)}`).join(' · ') : 'None: all of Tunisia'}</dd>
                {data.note && <><dt>Note</dt><dd>{data.note}</dd></>}
              </dl>
            </>
          )}
        </div>, document.body)}
    </>
  );
}
