import { useCallback, useEffect, useRef, useState } from 'react';
import { api, peek } from './api';

/**
 * GET a path whenever path or params change. Keeps the previous data while reloading.
 * Data already in the shared cache (see api.js) is shown on the first render, with no request,
 * so coming back to a page is instant. reload() always goes to the server.
 */
export function useApi(path, params) {
  const key = path ? path + JSON.stringify(params || {}) : null;
  const [state, setState] = useState(() => {
    const data = path ? peek(path, params) : undefined;
    return { data: data ?? null, error: null, loading: !!path && data === undefined };
  });
  const [tick, setTick] = useState(0);
  const first = useRef(true);

  useEffect(() => {
    if (!path) return undefined;
    const forced = tick > 0 && !first.current;
    first.current = false;
    const hit = forced ? undefined : peek(path, params);
    if (hit !== undefined) {
      setState((s) => (s.data === hit && !s.loading && !s.error ? s : { data: hit, error: null, loading: false }));
      return undefined;
    }
    let live = true;
    setState((s) => ({ ...s, loading: true, error: null }));
    api.get(path, params, { fresh: forced })
      .then((data) => live && setState({ data, error: null, loading: false }))
      .catch((error) => live && setState((s) => ({ ...s, error, loading: false })));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { ...state, reload };
}
