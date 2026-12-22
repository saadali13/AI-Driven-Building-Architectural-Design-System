import { beforeEach, describe, expect, it, vi } from 'vitest';
import { getCached, invalidateCache, setCached, swrFetch } from '../services/swrCache';

describe('swrCache (30s stale-while-revalidate)', () => {
  beforeEach(() => {
    invalidateCache();
    vi.restoreAllMocks();
  });

  it('fetches and caches on first miss, then returns cached immediately within 30s', async () => {
    const fetcher = vi.fn().mockResolvedValue({ items: [1, 2, 3] });
    const first = await swrFetch('projects:list', fetcher);
    const second = await swrFetch('projects:list', fetcher);
    expect(first).toEqual({ items: [1, 2, 3] });
    expect(second).toEqual({ items: [1, 2, 3] });
    expect(fetcher).toHaveBeenCalledTimes(1);
  });

  it('deduplicates concurrent in-flight fetches for the same key', async () => {
    let resolveFn!: (v: string) => void;
    const fetcher = vi.fn(
      () =>
        new Promise<string>((r) => {
          resolveFn = r;
        }),
    );
    const p1 = swrFetch('notices', fetcher);
    const p2 = swrFetch('notices', fetcher);
    resolveFn('ok');
    expect(await p1).toBe('ok');
    expect(await p2).toBe('ok');
    expect(fetcher).toHaveBeenCalledTimes(1);
  });

  it('returns stale data immediately after TTL and revalidates in background', async () => {
    vi.useFakeTimers();
    setCached('admin:dash', { count: 1 });
    vi.advanceTimersByTime(31_000);

    const onRevalidate = vi.fn();
    const fetcher = vi.fn().mockResolvedValue({ count: 2 });
    const immediate = await swrFetch('admin:dash', fetcher, { onRevalidate });
    expect(immediate).toEqual({ count: 1 });

    await vi.runAllTimersAsync();
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(onRevalidate).toHaveBeenCalledWith({ count: 2 });
    expect(getCached('admin:dash')?.data).toEqual({ count: 2 });
    vi.useRealTimers();
  });

  it('invalidates by prefix cleanly', () => {
    setCached('budget:1', { total: 100 });
    setCached('projects:1', { id: 1 });
    invalidateCache('budget:');
    expect(getCached('budget:1')).toBeNull();
    expect(getCached('projects:1')?.data).toEqual({ id: 1 });
  });
});
