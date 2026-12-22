/**
 * CSRF double-submit token (Website 1, Phase 2).
 *
 * The server sets a readable `archai_csrf` cookie next to the HttpOnly session cookie. Every state-changing
 * request sends the same value in the `X-CSRF-Token` header; a page on another site cannot read our cookie,
 * so it cannot forge the header.
 */
const COOKIE = 'archai_csrf';
export const CSRF_HEADER = 'X-CSRF-Token';

let inflight: Promise<string> | null = null;

export function readCsrfCookie(): string | null {
  if (typeof document === 'undefined') return null;
  for (const part of document.cookie.split(';')) {
    const [k, ...rest] = part.trim().split('=');
    if (k === COOKIE) return decodeURIComponent(rest.join('=')) || null;
  }
  return null;
}

/** The CSRF token, asking the server for one first when the cookie is not there yet. */
export async function ensureCsrf(): Promise<string> {
  const have = readCsrfCookie();
  if (have) return have;
  if (!inflight) {
    inflight = fetch('/api/auth/csrf', { credentials: 'same-origin', headers: { Accept: 'application/json' } })
      .then((r) => r.json().catch(() => ({})))
      .then((d) => readCsrfCookie() || String(d?.csrf_token || ''))
      .finally(() => {
        inflight = null;
      });
  }
  return inflight;
}

const SAFE = new Set(['GET', 'HEAD', 'OPTIONS']);

/** fetch() with the session cookie and, for writes, the CSRF header. */
export async function secureFetch(input: string, init: RequestInit = {}): Promise<Response> {
  const method = (init.method || 'GET').toUpperCase();
  const headers = new Headers(init.headers || {});
  if (!SAFE.has(method) && !headers.has(CSRF_HEADER)) {
    const token = await ensureCsrf();
    if (token) headers.set(CSRF_HEADER, token);
  }
  return fetch(input, { ...init, headers, credentials: 'same-origin' });
}
