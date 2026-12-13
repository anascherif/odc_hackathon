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
    throw new Error(`${method} /api${path}: ${res.status} ${detail}`);
  }
  return res.headers.get('content-type')?.includes('text/csv') ? res.blob() : res.json();
}

export const api = {
  get: (path, params) => call('GET', path + qs(params)),
  post: (path, body) => call('POST', path, body),
  patch: (path, body) => call('PATCH', path, body),
};
