import { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { api } from '@/lib/api';

const Ctx = createContext(null);
const EMPTY = { product: '', offer: '', gov: '', verdict: '', state: '', is_new: '', segment: '' };

/** One store for the global filters, shared by every view. */
export function FilterProvider({ children }) {
  const [filters, setFilters] = useState(EMPTY);
  const [meta, setMeta] = useState(null);

  useEffect(() => {
    try {
      const saved = JSON.parse(sessionStorage.getItem('nv-filters') || 'null');
      if (saved) setFilters({ ...EMPTY, ...saved });
    } catch (e) { /* ignore */ }
    api.get('/meta').then(setMeta).catch(() => setMeta({ error: true }));
  }, []);

  useEffect(() => { sessionStorage.setItem('nv-filters', JSON.stringify(filters)); }, [filters]);

  const value = useMemo(() => ({
    filters,
    meta,
    setFilter: (k, v) => setFilters((f) => ({ ...f, [k]: v })),
    reset: () => setFilters(EMPTY),
    active: Object.values(filters).filter(Boolean).length,
  }), [filters, meta]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export const useFilters = () => useContext(Ctx);
