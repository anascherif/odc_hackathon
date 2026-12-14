import { useEffect, useRef, useState } from 'react';
import { api } from '@/lib/api';
import { useApi } from '@/lib/useApi';
import { useFilters } from '@/state/filters';
import { date } from '@/lib/format';
import { Bone } from '@/components/ui/Skeleton';

const KEYS = { g: 'Governorate', d: 'Delegation', s: 'Site', metric: 'Colour', view: 'View' };
const FILTERS = { product: 'Product', offer: 'Offer', gov: 'Governorate filter', verdict: 'Verdict', state: 'Evaluation', is_new: 'Tenure' };

/** Save the current scope (drill-down, colour, filters) under a name, and restore it later. */
export default function SavedViews({ query, onRestore, onToast }) {
  const { filters, setFilter, meta } = useFilters();
  const nameOf = (k, v) => ((k === 'g' || k === 'gov') ? meta?.governorates?.find((g) => g.id === v)?.name || v : v);
  const [open, setOpen] = useState(false);
  const [name, setName] = useState('');
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState(null);
  const q = useApi(open ? '/views' : null);
  const box = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const close = (e) => { if (box.current && !box.current.contains(e.target)) { setOpen(false); setConfirm(false); } };
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, [open]);

  const scope = Object.fromEntries(Object.keys(KEYS).filter((k) => query[k]).map((k) => [k, query[k]]));
  const active = Object.fromEntries(Object.entries(filters).filter(([, v]) => v));
  const save = async () => {
    setError(null);
    try {
      await api.post('/views', { name: name.trim(), state: { query: scope, filters: active } });
      onToast?.(`View “${name.trim()}” saved`);
      setName(''); setConfirm(false); q.reload();
    } catch (e) { setError(e.message); }
  };
  const restore = (v) => {
    Object.keys(FILTERS).forEach((k) => setFilter(k, v.state?.filters?.[k] || ''));
    onRestore(v.state?.query || {});
    setOpen(false);
    onToast?.(`View “${v.name}” restored`);
  };

  return (
    <div className="nv-views" ref={box}>
      <button type="button" className={`btn btn-sm btn-outline-secondary${open ? ' on' : ''}`} onClick={() => setOpen((o) => !o)}>
        <span className="icon">bookmarks</span>Views
      </button>
      {open && (
        <div className="nv-views-pop">
          {!confirm ? (
            <form className="d-flex gap-2" onSubmit={(e) => { e.preventDefault(); if (name.trim()) setConfirm(true); }}>
              <input className="nv-input" placeholder="Name this view…" value={name} onChange={(e) => setName(e.target.value)} maxLength={60} />
              <button type="submit" className="btn btn-sm btn-primary" disabled={!name.trim()}>Save</button>
            </form>
          ) : (
            <div className="nv-views-confirm">
              <div className="caption mb-1">Save “{name.trim()}” with:</div>
              <ul>
                {Object.entries(scope).map(([k, v]) => <li key={k}><span>{KEYS[k]}</span>{nameOf(k, v)}</li>)}
                {Object.entries(active).map(([k, v]) => <li key={k}><span>{FILTERS[k] || k}</span>{nameOf(k, String(v))}</li>)}
                {!Object.keys(scope).length && !Object.keys(active).length && <li><span>Scope</span>All of Tunisia, no filter</li>}
              </ul>
              <div className="d-flex gap-2 justify-content-end">
                <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => setConfirm(false)}>Back</button>
                <button type="button" className="btn btn-sm btn-primary" onClick={save}>Confirm</button>
              </div>
            </div>
          )}
          {error && <div className="caption mt-1" style={{ color: 'var(--bad)' }}>{error}</div>}
          <div className="nv-views-list">
            {q.loading && !q.data && <div className="p-2" aria-busy="true" style={{ display: 'grid', gap: 8 }}><Bone w="70%" h={11} /><Bone w="55%" h={11} /></div>}
            {q.error && <div className="caption p-2">Saved views need the database (docker compose up db).</div>}
            {q.data?.length === 0 && <div className="caption p-2">No saved view yet.</div>}
            {q.data?.map((v) => (
              <button key={v.id} type="button" onClick={() => restore(v)}>
                <span className="icon">bookmark</span>
                <span className="flex-grow-1 text-start">{v.name}<small>{Object.entries(v.state?.query || {}).filter(([k]) => ['g', 'd', 's'].includes(k)).map(([k, x]) => nameOf(k, x)).join(' › ') || 'Tunisia'}</small></span>
                <span className="caption">{date(v.created_at)}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
