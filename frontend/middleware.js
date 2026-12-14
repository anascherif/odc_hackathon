import { NextResponse } from 'next/server';

/**
 * The /api proxy forwards to an API that has no login and trusts that only this machine reaches it.
 * A page on another site can point its own host name at 127.0.0.1 (DNS rebinding) and read the answers
 * as same-origin; the proxy would hide that from the API, because it sends its own Host upstream.
 * So the proxy answers only requests addressed to a known host. NV_ALLOWED_HOSTS adds names (comma-separated).
 */
const ALLOWED = new Set(['localhost', '127.0.0.1', '[::1]',
  ...(process.env.NV_ALLOWED_HOSTS || '').split(',').map((h) => h.trim().toLowerCase()).filter(Boolean)]);

function hostname(host) {
  const h = (host || '').toLowerCase();
  if (h.startsWith('[')) return h.slice(0, h.indexOf(']') + 1); // [::1]:3001
  return h.split(':')[0];
}

export function middleware(request) {
  if (!ALLOWED.has(hostname(request.headers.get('host')))) {
    return NextResponse.json({ detail: 'Unknown host' }, { status: 400 });
  }
  return NextResponse.next();
}

export const config = { matcher: '/api/:path*' };
