export interface CacheEntry<T> {
  data: T;
  ts: number;
}

const DEFAULT_TTL_MS = 30_000;
const store = new Map<string, CacheEntry<unknown>>();
const inflight = new Map<string, Promise<unknown>>();

export function getCached<T>(key: string, ttlMs = DEFAULT_TTL_MS): { data: T; stale: boolean } | null {
  const entry = store.get(key) as CacheEntry<T> | undefined;
  if (!entry) return null;
  const age = Date.now() - entry.ts;
  return {
    data: entry.data,
    stale: age >= ttlMs,
  };
}

export function setCached<T>(key: string, data: T): void {
  store.set(key, { data, ts: Date.now() });
}

export function invalidateCache(prefix?: string): void {
  if (!prefix) {
    store.clear();
    return;
  }
  for (const k of Array.from(store.keys())) {
    if (k.startsWith(prefix)) {
      store.delete(k);
    }
  }
}

/**
 * 30s Stale-While-Revalidate GET helper.
 * - If a cached value exists (within 30s), returns it immediately and silently revalidates in background.
 * - Deduplicates concurrent fetches for the same key.
 */
export async function swrFetch<T>(
  key: string,
  fetcher: () => Promise<T>,
  options?: { ttlMs?: number; onRevalidate?: (fresh: T) => void }
): Promise<T> {
  const ttlMs = options?.ttlMs ?? DEFAULT_TTL_MS;
  const hit = getCached<T>(key, ttlMs);

  const runFetch = (): Promise<T> => {
    const existing = inflight.get(key) as Promise<T> | undefined;
    if (existing) return existing;
    const p = fetcher()
      .then((fresh) => {
        setCached(key, fresh);
        options?.onRevalidate?.(fresh);
        return fresh;
      })
      .finally(() => {
        inflight.delete(key);
      });
    inflight.set(key, p);
    return p;
  };

  if (hit) {
    if (hit.stale) {
      void runFetch().catch(() => {});
    }
    return hit.data;
  }

  return runFetch();
}
