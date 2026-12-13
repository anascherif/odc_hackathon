export function qs(params = {}) {
  const p = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') p.set(k, v);
  });
  const s = p.toString();
  return s ? `?${s}` : '';
}

async function call(method, path, body) {
  const res = await fetch(`/api${path}`, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail || detail; } catch (e) { /* not JSON */ }
    // status kept on the error, so a screen can tell 'nothing here' (404) from a failure
    throw Object.assign(new Error(`${method} /api${path}: ${res.status} ${detail}`), { status: res.status, detail });
  }
  return res.headers.get('content-type')?.includes('text/csv') ? res.blob() : res.json();
}

// GET cache shared by every page: going back to a page shows its data at once instead of
// downloading it again (the map's site layer alone is ~2 MB). It lives in this tab's memory only,
// never on disk (the API sends no-store for customer data), and any write empties it.
const TTL = 5 * 60 * 1000;
const MAX = 200;
const cache = new Map(); // url -> { at, data }
const inflight = new Map(); // url -> Promise, so two components asking for the same url share one request

function cachedGet(url, { fresh = false } = {}) {
  const hit = cache.get(url);
  if (!fresh && hit && Date.now() - hit.at < TTL) return Promise.resolve(hit.data);
  if (!fresh && inflight.has(url)) return inflight.get(url);
  const p = call('GET', url)
    .then((data) => {
      if (!(data instanceof Blob)) {
        cache.delete(url); // re-insert so the oldest entry is first
        cache.set(url, { at: Date.now(), data });
        if (cache.size > MAX) cache.delete(cache.keys().next().value);
      }
      return data;
    })
    .finally(() => { if (inflight.get(url) === p) inflight.delete(url); });
  inflight.set(url, p);
  return p;
}

/** The cached data for a GET if it is still fresh, else undefined. Synchronous, for a first render. */
export function peek(path, params) {
  const hit = cache.get(path + qs(params));
  return hit && Date.now() - hit.at < TTL ? hit.data : undefined;
}

export function clearCache() { cache.clear(); }

// POSTs that only compute or preview change nothing, so they keep the cache (the map stays warm
// while the assistant or the twin is used). Confirmed actions, status changes, saved views and exports do.
const READ_ONLY_POST = /^\/(agent\/chat|twin\/simulate)$|\/preview$/;
const write = (method) => (path, body) => {
  const p = call(method, path, body);
  if (method !== 'POST' || !READ_ONLY_POST.test(path)) p.finally(clearCache).catch(() => {});
  return p;
};

export const api = {
  get: (path, params, opts) => cachedGet(path + qs(params), opts),
  post: write('POST'),
  patch: write('PATCH'),
};
