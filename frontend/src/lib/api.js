// API client. Every call goes to /api/* on the same origin (rewritten by next.config.js).

export class ApiError extends Error {
  constructor(message, { status, path, body } = {}) {
    super(message)
    this.status = status
    this.path = path
    this.body = body
  }
}

function toQuery(params = {}) {
  const q = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === '' || v === 'all') continue
    q.set(k, String(v))
  }
  const s = q.toString()
  return s ? `?${s}` : ''
}

async function request(method, path, { params, body, signal } = {}) {
  const url = `/api${path}${toQuery(params)}`
  let res
  try {
    res = await fetch(url, {
      method,
      signal,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch (err) {
    if (err.name === 'AbortError') throw err
    throw new ApiError('The API cannot be reached. Is the SSH tunnel open on port 8000?', { path: url })
  }
  const text = await res.text()
  let data = null
  try { data = text ? JSON.parse(text) : null } catch { data = text }
  if (!res.ok) {
    const detail = data && typeof data === 'object' ? data.detail : null
    throw new ApiError(typeof detail === 'string' ? detail : `${method} ${url} failed (${res.status})`, { status: res.status, path: url, body: data })
  }
  return data
}

export const api = {
  get: (path, params, opts) => request('GET', path, { params, ...opts }),
  post: (path, body, opts) => request('POST', path, { body, ...opts }),
  patch: (path, body, opts) => request('PATCH', path, { body, ...opts }),
}

// Filters shared by every list and map endpoint (architecture.md section 5).
export function filterParams(filters) {
  return {
    period_type: filters.periodType,
    period: filters.period,
    product: filters.product,
    offer: filters.offer,
    segment: filters.segment,
    usage: filters.usage,
    gov: filters.gov,
  }
}
