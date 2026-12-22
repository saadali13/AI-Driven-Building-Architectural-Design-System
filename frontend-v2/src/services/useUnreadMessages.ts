import { useCallback, useEffect, useState } from 'react';
import { useAuth } from '../auth/useAuth';
import { communityApi } from './communityApi';
import { usePublicConfig } from './publicConfig';

export const MESSAGES_UPDATED_EVENT = 'archicraft:messages-updated';

export function emitMessagesUpdated(): void {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent(MESSAGES_UPDATED_EVENT));
  }
}

export function useUnreadMessagesCount(): number {
  const { user } = useAuth();
  const cfg = usePublicConfig();
  const [unreadTotal, setUnreadTotal] = useState(0);

  const refresh = useCallback(async () => {
    if (!user || cfg?.feature_messaging === false) return;
    if (typeof document !== 'undefined' && document.visibilityState === 'hidden') return;
    try {
      const res = await communityApi.getConversations();
      const total =
        typeof res.unread_total === 'number'
          ? res.unread_total
          : (res.items || []).reduce((sum, item) => sum + Number(item.unread || 0), 0);
      setUnreadTotal(total);
    } catch {
      // ignore background poll errors
    }
  }, [user, cfg?.feature_messaging]);

  useEffect(() => {
    if (!user || cfg?.feature_messaging === false) {
      setUnreadTotal(0);
      return;
    }

    void refresh();

    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') {
        void refresh();
      }
    }, 20_000);

    const onVisibility = () => {
      if (document.visibilityState === 'visible') {
        void refresh();
      }
    };

    const onMessagesUpdated = () => {
      void refresh();
    };

    document.addEventListener('visibilitychange', onVisibility);
    window.addEventListener(MESSAGES_UPDATED_EVENT, onMessagesUpdated);

    return () => {
      window.clearInterval(timer);
      document.removeEventListener('visibilitychange', onVisibility);
      window.removeEventListener(MESSAGES_UPDATED_EVENT, onMessagesUpdated);
    };
  }, [user, cfg?.feature_messaging, refresh]);

  return unreadTotal;
}
