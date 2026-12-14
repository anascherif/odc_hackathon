import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { api } from '@/lib/api';
import { useFilters } from '@/state/filters';
import { num } from '@/lib/format';
import { Bone } from '@/components/ui/Skeleton';

const FILTER_NAMES = { product: 'Product', gov: 'Governorate', deleg: 'Delegation', site: 'Site', offer: 'Offer', verdict: 'Verdict', state: 'Evaluation', is_new: 'New customer', preset: 'List' };

/** Wrap a figure: a click opens its proof card (what it counts, source, filters, rows). */
export default function Proof({ metric, scope = {}, children, block = false }) {
  const { filters, meta } = useFilters();
  const nameOf = (k, v) => (k === 'gov' ? meta?.governorates?.find((g) => g.id === v)?.name || v : v);
  const btn = useRef(null);
  const [pos, setPos] = useState(null); // the anchor's rect while open
  const [style, setStyle] = useState(null);
  const card = useRef(null);
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const open = (e) => {
    e.stopPropagation();
    if (pos) { setPos(null); return; }
    setPos(btn.current.getBoundingClientRect());
    setStyle(null); setData(null); setError(null);
    api.get(`/proof/${metric}`, { ...filters, ...scope }).then(setData).catch(setError);
  };

  // place the card from its real size once it is drawn, and again when its content arrives:
  // the side with more room, clamped inside the window, scrolling inside if it is still too tall
  useLayoutEffect(() => {
    if (!pos || !card.current) return;
    const M = 12; const G = 8; const vh = window.innerHeight; const vw = window.innerWidth;
    const w = card.current.offsetWidth; const h = card.current.scrollHeight;
    const roomBelow = vh - pos.bottom - G - M; const roomAbove = pos.top - G - M;
    const below = h <= roomBelow || roomBelow >= roomAbove;
    const room = below ? roomBelow : roomAbove;
    const height = Math.min(h, Math.max(room, 160));
    const top = below ? Math.min(pos.bottom + G, vh - M - height) : Math.max(M, pos.top - G - height);
    setStyle({ left: Math.min(vw - w - M, Math.max(M, pos.left)), top, maxHeight: height, overflowY: h > height ? 'auto' : undefined, transformOrigin: below ? 'top left' : 'bottom left' });
  }, [pos, data, error]);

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
        <div ref={card} className="nv-proof" style={style || { left: -9999, top: 0 }} role="dialog" aria-label="Proof card">
          <div className="nv-proof-head"><span className="icon">verified</span>Proof card</div>
          {error && <div className="caption" style={{ color: 'var(--bad)' }}>Could not load the proof.</div>}
          {!data && !error && <div aria-busy="true" aria-label="Loading the proof" style={{ display: 'grid', gap: 8 }}><Bone w="60%" h={13} /><Bone w="92%" h={10} /><Bone w="78%" h={10} /><Bone w="85%" h={10} /></div>}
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
