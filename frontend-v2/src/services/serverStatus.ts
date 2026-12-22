import { useEffect, useState } from 'react';

export const SERVER_UNREACHABLE_MESSAGE =
  "Can't reach the ArchiCraft server. It may be starting or stopped — please try again in a moment.";

export const DATABASE_UNREACHABLE_MESSAGE =
  "Can't reach the server/database right now — please try again in a moment.";

export function isUnreachableStatus(status: number): boolean {
  return status === 502 || status === 503 || status === 504;
}

export function isNetworkError(err: unknown): boolean {
  if (err instanceof TypeError) return true;
  const msg = String((err as any)?.message || '');
  return (
    msg.includes('Failed to fetch') ||
    msg.includes('NetworkError') ||
    msg.includes('Network request failed') ||
    msg.includes('Load failed') ||
    msg.includes('ECONNREFUSED')
  );
}

let isOffline = false;
let pollTimer: number | null = null;
const listeners = new Set<(offline: boolean) => void>();

function notify() {
  listeners.forEach((fn) => fn(isOffline));
}

function stopPolling() {
  if (pollTimer !== null && typeof window !== 'undefined') {
    window.clearInterval(pollTimer);
    pollTimer = null;
  }
}

function startPolling() {
  if (pollTimer !== null || typeof window === 'undefined') return;
  pollTimer = window.setInterval(async () => {
    try {
      const res = await fetch('/api/config/public', {
        method: 'GET',
        headers: { Accept: 'application/json' },
      });
      if (res.status === 200) {
        reportServerOnline();
      }
    } catch {
      // still offline
    }
  }, 5000);
}

export function reportServerOffline(): void {
  if (!isOffline) {
    isOffline = true;
    notify();
  }
  startPolling();
}

export function reportServerOnline(): void {
  stopPolling();
  if (isOffline) {
    isOffline = false;
    notify();
  }
}

export function useServerOffline(): boolean {
  const [offline, setOffline] = useState<boolean>(isOffline);

  useEffect(() => {
    listeners.add(setOffline);
    return () => {
      listeners.delete(setOffline);
    };
  }, []);

  return offline;
}
