import { describe, it, expect, vi, afterEach } from 'vitest';
import { secureFetch } from '../services/csrf';
import { apiFetch } from '../services/apiService';

describe('cookie session + CSRF (Website 1, Phase 2)', () => {
  afterEach(() => vi.restoreAllMocks());

  it('sends the CSRF header on writes, not on reads, and never a bearer token', async () => {
    const seen: { url: string; init: RequestInit }[] = [];
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url: any, init: any) => {
      seen.push({ url: String(url), init });
      return new Response('{}', { status: 200 });
    });
    await secureFetch('/api/projects', { method: 'GET' });
    await apiFetch('/api/projects/save', { method: 'POST', body: '{}' });
    const get = new Headers(seen[0].init.headers);
    const post = new Headers(seen[1].init.headers);
    expect(get.get('X-CSRF-Token')).toBeNull();
    expect(post.get('X-CSRF-Token')).toBe('test-csrf-token');
    expect(post.get('Authorization')).toBeNull();
    expect(seen.every((s) => s.init.credentials === 'same-origin')).toBe(true);
  });

  it('keeps no session token in localStorage', () => {
    expect(localStorage.getItem('archicraft_v2_token')).toBeNull();
  });
});
