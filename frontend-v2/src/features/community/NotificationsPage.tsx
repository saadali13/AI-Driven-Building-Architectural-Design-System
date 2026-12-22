import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, Check, CheckCheck } from 'lucide-react';
import { Badge, Button, Card, EmptyState, PageHeader, Skeleton, Toast } from '../../design-system';
import { useAuth } from '../../auth/useAuth';
import { communityApi, normalizeNoticeLink, type NoticeItem } from '../../services/communityApi';
import { formatRelativeTime } from '../admin/components/formatters';

export const NotificationsPage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [items, setItems] = useState<NoticeItem[]>([]);
  const [unread, setUnread] = useState(0);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<'all' | 'unread'>('all');
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const res = await communityApi.getNotices();
      setItems(res.items || []);
      setUnread(res.unread || 0);
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void Promise.resolve().then(load);
  }, []);

  const markAllRead = async () => {
    const prevItems = items;
    const prevUnread = unread;
    setItems((cur) => cur.map((n) => ({ ...n, read: true })));
    setUnread(0);
    try {
      await communityApi.markNoticesRead({ all: true });
    } catch (err: any) {
      setItems(prevItems);
      setUnread(prevUnread);
      setToast({ type: 'error', msg: err?.message || 'Could not mark notifications as read.' });
    }
  };

  const openNotice = async (n: NoticeItem) => {
    if (!n.read) {
      const prevItems = items;
      const prevUnread = unread;
      setItems((cur) => cur.map((item) => (item.id === n.id ? { ...item, read: true } : item)));
      setUnread((u) => Math.max(0, u - 1));
      communityApi.markNoticesRead({ ids: [n.id] }).catch(() => {
        setItems(prevItems);
        setUnread(prevUnread);
      });
    }
    if (n.link) {
      navigate(normalizeNoticeLink(n.link, user?.role) || n.link);
    }
  };

  const markOneRead = async (e: React.MouseEvent, id: NoticeItem['id']) => {
    e.stopPropagation();
    const prevItems = items;
    const prevUnread = unread;
    setItems((cur) => cur.map((item) => (item.id === id ? { ...item, read: true } : item)));
    setUnread((u) => Math.max(0, u - 1));
    try {
      await communityApi.markNoticesRead({ ids: [id] });
    } catch (err: any) {
      setItems(prevItems);
      setUnread(prevUnread);
      setToast({ type: 'error', msg: err?.message || 'Could not mark notification as read.' });
    }
  };

  const visibleItems = useMemo(
    () => (filter === 'unread' ? items.filter((n) => !n.read) : items),
    [items, filter]
  );

  return (
    <div className="space-y-6">
      {toast && <Toast tone={toast.type === 'error' ? 'danger' : 'success'} title={toast.msg} onDismiss={() => setToast(null)} />}
      <PageHeader
        title="Notifications"
        description={`${unread} unread notifications`}
        actions={
          <div className="flex items-center gap-2">
            <div className="inline-flex rounded-[var(--radius-sm)] border border-[var(--border)] bg-[var(--surface-1)] p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setFilter('all')}
                className={`px-2.5 py-1 rounded-[4px] font-medium cursor-pointer transition-colors ${
                  filter === 'all' ? 'bg-[var(--surface-2)] text-[var(--ink)]' : 'text-[var(--muted)]'
                }`}
              >
                All ({items.length})
              </button>
              <button
                type="button"
                onClick={() => setFilter('unread')}
                className={`px-2.5 py-1 rounded-[4px] font-medium cursor-pointer transition-colors ${
                  filter === 'unread' ? 'bg-[var(--surface-2)] text-[var(--ink)]' : 'text-[var(--muted)]'
                }`}
              >
                Unread ({unread})
              </button>
            </div>
            {unread > 0 && (
              <Button variant="secondary" size="sm" leftIcon={<CheckCheck className="h-3.5 w-3.5" />} onClick={() => void markAllRead()}>
                Mark all read
              </Button>
            )}
          </div>
        }
      />

      {loading ? (
        <div className="space-y-2.5">
          {[1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-16 w-full rounded-[12px]" />
          ))}
        </div>
      ) : visibleItems.length === 0 ? (
        <Card padding="lg" className="rounded-[12px] bg-[var(--surface-1)] border-[var(--border)]">
          <EmptyState
            icon={<Bell className="h-5 w-5" />}
            title={filter === 'unread' ? 'No unread notifications' : 'All caught up'}
            description={
              filter === 'unread'
                ? 'You have read all your recent studio notifications.'
                : 'Notifications about verifications, messages, complaints, and designs will appear here.'
            }
            action={
              filter === 'unread' && items.length > 0 ? (
                <Button variant="secondary" size="sm" onClick={() => setFilter('all')}>
                  Show all notifications
                </Button>
              ) : undefined
            }
          />
        </Card>
      ) : (
        <Card padding="none" className="rounded-[12px] bg-[var(--surface-1)] border-[var(--border)] divide-y divide-[var(--border)] overflow-hidden">
          {visibleItems.map((n) => (
            <div
              key={String(n.id)}
              onClick={() => void openNotice(n)}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  void openNotice(n);
                }
              }}
              className={`w-full text-left p-4 hover:bg-[var(--surface-2)] transition-colors flex items-start justify-between gap-3 cursor-pointer ${
                n.read ? '' : 'bg-[var(--accent-soft)]/25'
              }`}
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <p className="text-xs font-bold text-[var(--ink)]">{n.title}</p>
                  {!n.read && <Badge tone="accent">Unread</Badge>}
                </div>
                {n.body && <p className="text-xs text-[var(--muted)]">{n.body}</p>}
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <span className="text-[11px] font-mono text-[var(--muted)]">
                  {formatRelativeTime(n.created_at)}
                </span>
                {!n.read && (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={(e) => void markOneRead(e, n.id)}
                    aria-label="Mark notification read"
                    title="Mark read"
                  >
                    <Check className="h-3.5 w-3.5" />
                  </Button>
                )}
              </div>
            </div>
          ))}
        </Card>
      )}
    </div>
  );
};
