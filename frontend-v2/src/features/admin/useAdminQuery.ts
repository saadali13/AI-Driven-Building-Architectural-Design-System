import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { AdminApiError } from './adminApi';

export interface AdminQueryState<T> {
  data: T | null;
  loading: boolean;
  error: AdminApiError | null;
  notEnabled: boolean;
  forbidden: boolean;
  endpoint: string;
  refetch: () => Promise<void>;
  setData: React.Dispatch<React.SetStateAction<T | null>>;
}

export function useAdminQuery<T>(
  fetcher: () => Promise<T>,
  endpoint: string,
  deps: unknown[] = []
): AdminQueryState<T> {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<AdminApiError | null>(null);

  const fetcherRef = useRef(fetcher);
  useEffect(() => {
    fetcherRef.current = fetcher;
  }, [fetcher]);

  const execute = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await fetcherRef.current();
      setData(result);
    } catch (err: any) {
      if (err instanceof AdminApiError) {
        setError(err);
      } else {
        setError(new AdminApiError(0, err?.message || 'Unexpected error.', 'SERVER_ERROR', endpoint));
      }
    } finally {
      setLoading(false);
    }
  }, [endpoint]);

  useEffect(() => {
    let cancelled = false;
    void Promise.resolve().then(async () => {
      if (cancelled) return;
      await execute();
    });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [execute, ...deps]);

  return {
    data,
    loading,
    error,
    notEnabled: error?.kind === 'NOT_ENABLED',
    forbidden: error?.kind === 'FORBIDDEN',
    endpoint: error?.endpoint || endpoint,
    refetch: execute,
    setData,
  };
}

/**
 * Syncs pagination, sort, search, and filter values with the URL query string
 * so admin views are shareable and browser back/forward works cleanly.
 */
export function useUrlQueryState<T extends Record<string, string>>(defaults: T) {
  const [searchParams, setSearchParams] = useSearchParams();

  const values = useMemo(() => {
    const out: Record<string, string> = { ...defaults };
    for (const key of Object.keys(defaults)) {
      const v = searchParams.get(key);
      if (v !== null) out[key] = v;
    }
    return out as T;
  }, [searchParams, defaults]);

  const setValues = useCallback(
    (patch: Partial<T>, resetPage = true) => {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          for (const [k, v] of Object.entries(patch)) {
            if (v === undefined || v === '' || v === defaults[k]) {
              next.delete(k);
            } else {
              next.set(k, String(v));
            }
          }
          if (resetPage && !('page' in patch) && 'page' in defaults) {
            next.delete('page');
          }
          return next;
        },
        { replace: true }
      );
    },
    [setSearchParams, defaults]
  );

  const resetAll = useCallback(() => {
    setSearchParams({}, { replace: true });
  }, [setSearchParams]);

  return { values, setValues, resetAll };
}
