import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  ArrowLeft,
  BadgeCheck,
  Clock,
  Flag,
  MessageSquare,
  Search,
} from 'lucide-react';
import { motion, useReducedMotion } from 'motion/react';
import { Button, Card, EmptyState, ErrorBanner, PageHeader, Skeleton, Toast } from '../../design-system';
import { useAuth } from '../../auth/useAuth';
import {
  CommunityApiError,
  communityApi,
  type ConversationItem,
} from '../../services/communityApi';
import { usePublicConfig } from '../../services/publicConfig';
import { formatRelativeTime } from '../admin/components/formatters';
import { ThreadPanel } from './ThreadPanel';

const AVATAR_COLORS = ['#0F1B2D', '#0F766E', '#B4532A', '#1E3A5F', '#4338CA', '#15803D'];

function getAvatarColor(seed: string): string {
  let h = 0;
  for (const ch of seed) h = (h * 31 + ch.codePointAt(0)!) >>> 0;
  return AVATAR_COLORS[h % AVATAR_COLORS.length];
}

function getInitials(name: string): string {
  const parts = (name || 'U').trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${Array.from(parts[0])[0] || ''}${Array.from(parts[1])[0] || ''}`.toUpperCase();
  }
  return (Array.from(name.trim() || 'U')[0] || 'U').toUpperCase();
}

function roleLabel(role?: string): string {
  const r = String(role || '').toLowerCase();
  if (r === 'customer' || r === 'homeowner') return 'Homeowner';
  if (r === 'architect') return 'Architect';
  if (r === 'contractor') return 'Contractor';
  if (r === 'provider') return 'Provider';
  if (r === 'admin') return 'Admin';
  return r ? r.charAt(0).toUpperCase() + r.slice(1) : 'Member';
}

function toMs(ts?: number | string | null): number {
  if (!ts) return 0;
  const n = Number(ts);
  if (Number.isFinite(n)) return n < 1e12 ? n * 1000 : n;
  const parsed = Date.parse(String(ts));
  return Number.isFinite(parsed) ? parsed : 0;
}

function dayKey(ts?: number | string | null): string {
  const ms = toMs(ts);
  if (!ms) return '';
  const d = new Date(ms);
  return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
}

function formatDayLabel(ts?: number | string | null): string {
  const ms = toMs(ts);
  if (!ms) return '';
  const d = new Date(ms);
  const now = new Date();
  const todayStart = new Date(now.getFullYear(), now.getDate()).getTime();
  const msgStart = new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const diffDays = Math.round((todayStart - msgStart) / 86_400_000);
  if (diffDays === 0) return 'Today';
  if (diffDays === 1) return 'Yesterday';
  return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
}

function formatMessageTime(ts?: number | string | null): string {
  const ms = toMs(ts);
  if (!ms) return '';
  return new Date(ms).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

const MAX_MESSAGE_CHARS = 2000;

export const MessagesPage: React.FC<{ embedded?: boolean; onFindPros?: () => void }> = ({
  embedded = false,
  onFindPros,
}) => {
  const { user } = useAuth();
  const publicConfig = usePublicConfig();
  const reducedMotion = useReducedMotion();
  const [searchParams, setSearchParams] = useSearchParams();
  const queryConvId = searchParams.get('conversation');

  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | number | null>(queryConvId);
  const [threadPeer, setThreadPeer] = useState<ConversationItem['with'] | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [featureClosed, setFeatureClosed] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const loadConversations = useCallback(async (showSpinner = false) => {
    if (showSpinner) {
      setLoading(true);
      setLoadError(null);
    }
    try {
      const res = await communityApi.getConversations();
      setConversations(res.items || []);
      setLoadError(null);
    } catch (err: any) {
      if (err instanceof CommunityApiError && err.status === 403 && err.feature === 'feature_messaging') {
        setFeatureClosed(true);
      } else if (showSpinner) {
        setLoadError(err?.message || 'Could not load conversations.');
      }
      if (showSpinner) setConversations([]);
    } finally {
      if (showSpinner) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadConversations(true);
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') {
        void loadConversations(false);
      }
    }, 20_000);
    return () => window.clearInterval(timer);
  }, [loadConversations]);

  // Sync URL ?conversation=<id> when navigated directly
  useEffect(() => {
    if (queryConvId && String(queryConvId) !== String(selectedId)) {
      setSelectedId(queryConvId);
    }
  }, [queryConvId, selectedId]);

  const selectConversation = (id: string | number | null) => {
    setSelectedId(id);
    if (id !== null) {
      setConversations((prev) => prev.map((c) => (String(c.id) === String(id) ? { ...c, unread: 0 } : c)));
    }
    const next = new URLSearchParams(searchParams);
    if (id !== null) {
      next.set('conversation', String(id));
    } else {
      next.delete('conversation');
    }
    setSearchParams(next, { replace: true });
  };

  const handleReportThread = async () => {
    if (!selectedId) return;
    try {
      await communityApi.createReport({
        kind: 'conversation',
        target_id: selectedId,
        reason: 'abuse',
        details: 'Thread reported from inbox',
      });
      setToast({ type: 'success', msg: 'Conversation reported to moderators.' });
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Report failed.' });
    }
  };

  const sortedAndFiltered = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const sorted = [...conversations].sort(
      (a, b) => toMs(b.last_at || b.updated_at) - toMs(a.last_at || a.updated_at)
    );
    if (!q) return sorted;
    return sorted.filter((c) => {
      const name = (c.with?.name || c.peer_name || c.title || '').toLowerCase();
      return name.includes(q);
    });
  }, [conversations, searchQuery]);

  if (publicConfig?.feature_messaging === false || featureClosed) {
    return (
      <div className="space-y-6">
        {!embedded && <PageHeader title="Messages" description="Direct conversations with professionals and clients." />}
        <Card padding="lg" className="rounded-[12px]">
          <EmptyState
            icon={<Clock className="h-5 w-5" />}
            title="Messaging is switched off"
            description="Messaging is switched off by the site admin."
          />
        </Card>
      </div>
    );
  }

  const selectedConv = conversations.find((c) => String(c.id) === String(selectedId)) || null;
  const activePeer = selectedConv?.with || threadPeer;
  const activePeerName = activePeer?.name || selectedConv?.peer_name || selectedConv?.title || (selectedId ? `Conversation #${selectedId}` : '');

  const isProRole =
    user?.role === 'architect' || user?.role === 'contractor' || user?.role === 'provider';
  const listingsPath =
    user?.role === 'architect'
      ? '/app/architect/listings'
      : user?.role === 'contractor'
      ? '/app/contractor/listings'
      : '/app/provider/services';

  return (
    <div className="space-y-5 min-w-0">
      {toast && (
        <Toast
          tone={toast.type === 'error' ? 'danger' : 'success'}
          title={toast.msg}
          onDismiss={() => setToast(null)}
        />
      )}

      {!embedded && <PageHeader title="Messages" description="Your conversations and project inquiries." />}

      {loadError && <ErrorBanner message={loadError} onRetry={() => void loadConversations(true)} />}

      {loading ? (
        <Skeleton className="h-72 w-full rounded-[12px]" />
      ) : conversations.length === 0 ? (
        <Card padding="lg" className="rounded-[12px] bg-white">
          <EmptyState
            icon={<MessageSquare className="h-5 w-5" />}
            title="No messages yet"
            description={
              isProRole
                ? 'Clients reach you through your marketplace listing'
                : 'Start a conversation with a verified architect, contractor, or service provider.'
            }
            action={
              onFindPros ? (
                <Button variant="primary" size="sm" onClick={onFindPros}>
                  Find a professional
                </Button>
              ) : (
                <Link to={isProRole ? listingsPath : '/marketplace'}>
                  <Button variant="primary" size="sm">
                    {isProRole ? 'View your listing' : 'Find a professional'}
                  </Button>
                </Link>
              )
            }
          />
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-12 gap-4 min-h-[520px]">
          {/* Left Pane: Conversation List */}
          <Card
            padding="none"
            className={`md:col-span-5 lg:col-span-4 rounded-[12px] overflow-hidden bg-white flex flex-col ${
              selectedId ? 'hidden md:flex' : 'flex'
            }`}
          >
            <div className="p-3 border-b border-line bg-[#FAF8F5]">
              <div className="relative">
                <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="search"
                  aria-label="Search conversations by name"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search by name..."
                  className="h-9 w-full pl-8 pr-3 rounded-[8px] border border-line text-xs bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                />
              </div>
            </div>

            <div className="divide-y divide-line overflow-y-auto flex-1 max-h-[520px]">
              {sortedAndFiltered.length === 0 ? (
                <div className="p-6 text-center text-xs text-slate-500">
                  No conversations match "{searchQuery}".
                </div>
              ) : (
                sortedAndFiltered.map((c, idx) => {
                  const unreadCount = Number(c.unread || 0);
                  const isUnread = unreadCount > 0;
                  const isSelected = String(selectedId) === String(c.id);
                  const peerName = c.with?.name || c.peer_name || c.title || `Conversation #${c.id}`;
                  const peerRole = c.with?.role ? roleLabel(c.with.role) : null;
                  const timestamp = c.last_at || c.updated_at;
                  const preview = c.last_message
                    ? `${c.last_from_me ? 'You: ' : ''}${c.last_message}`
                    : 'No messages yet';

                  return (
                    <motion.button
                      key={String(c.id)}
                      type="button"
                      initial={reducedMotion ? undefined : { opacity: 0, y: 6 }}
                      animate={reducedMotion ? undefined : { opacity: 1, y: 0 }}
                      transition={
                        reducedMotion
                          ? { duration: 0 }
                          : { duration: 0.18, delay: Math.min(idx * 0.03, 0.24) }
                      }
                      onClick={() => selectConversation(c.id)}
                      className={`w-full text-left p-3.5 text-xs hover:bg-[var(--surface-2)] cursor-pointer transition-colors min-w-0 flex items-start gap-3 ${
                        isSelected
                          ? 'bg-[#C6F35E]/15 border-l-2 border-l-[#C6F35E]'
                          : 'bg-[var(--surface)]'
                      }`}
                    >
                      <div
                        className="h-9 w-9 rounded-full text-white font-bold text-xs flex items-center justify-center shrink-0 select-none"
                        style={{ backgroundColor: getAvatarColor(peerName) }}
                        aria-hidden="true"
                      >
                        {getInitials(peerName)}
                      </div>

                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex items-center justify-between gap-2 min-w-0">
                          <div className="flex items-center gap-1.5 min-w-0">
                            <span className={`truncate text-ink-900 ${isUnread ? 'font-bold' : 'font-semibold'}`}>
                              {peerName}
                            </span>
                            {c.with?.verified && (
                              <BadgeCheck
                                className="h-3.5 w-3.5 text-emerald-600 shrink-0"
                                aria-label="Verified professional"
                              />
                            )}
                          </div>
                          {timestamp && (
                            <span className="text-[10px] text-slate-500 shrink-0 tabular-nums">
                              {formatRelativeTime(timestamp)}
                            </span>
                          )}
                        </div>

                        <div className="flex items-center justify-between gap-2 min-w-0">
                          <p
                            className={`text-[11px] truncate ${
                              isUnread ? 'font-semibold text-ink-900' : 'text-slate-500'
                            }`}
                          >
                            {preview}
                          </p>
                          <div className="flex items-center gap-1.5 shrink-0">
                            {peerRole && (
                              <span className="px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 text-[10px] font-medium">
                                {peerRole}
                              </span>
                            )}
                            {isUnread && (
                              <span
                                className="px-1.5 py-0.5 rounded-full bg-[var(--primary)] text-white text-[10px] font-mono font-bold leading-none tabular-nums"
                                aria-label={`${unreadCount} unread messages`}
                              >
                                {unreadCount}
                              </span>
                            )}
                          </div>
                        </div>
                      </div>
                    </motion.button>
                  );
                })
              )}
            </div>
          </Card>

          {/* Right Pane: Thread */}
          <Card
            padding="none"
            className={`md:col-span-7 lg:col-span-8 rounded-[12px] bg-white flex flex-col justify-between min-w-0 overflow-hidden ${
              selectedId ? 'flex' : 'hidden md:flex'
            }`}
          >
            {!selectedId ? (
              <div className="m-auto p-8 text-center space-y-2">
                <MessageSquare className="h-8 w-8 text-slate-300 mx-auto" />
                <p className="text-xs font-medium text-slate-500">Select a conversation to view messages.</p>
              </div>
            ) : (
              <>
                {/* Thread Header */}
                <div className="px-4 py-3 border-b border-line flex items-center justify-between gap-2 bg-[#FAF8F5] min-w-0">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <button
                      type="button"
                      onClick={() => selectConversation(null)}
                      aria-label="Back to conversations"
                      className="md:hidden p-1.5 rounded hover:bg-white text-ink-900 cursor-pointer shrink-0"
                    >
                      <ArrowLeft className="h-4 w-4" />
                    </button>
                    <div
                      className="h-8 w-8 rounded-full text-white font-bold text-xs flex items-center justify-center shrink-0 select-none"
                      style={{ backgroundColor: getAvatarColor(activePeerName) }}
                      aria-hidden="true"
                    >
                      {getInitials(activePeerName)}
                    </div>
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 min-w-0">
                        <p className="text-sm font-bold text-ink-900 truncate">{activePeerName}</p>
                        {activePeer?.verified && (
                          <BadgeCheck className="h-3.5 w-3.5 text-emerald-600 shrink-0" aria-label="Verified" />
                        )}
                        {activePeer?.role && (
                          <span className="px-1.5 py-0.5 rounded bg-white border border-line text-[10px] font-medium text-slate-600 shrink-0">
                            {roleLabel(activePeer.role)}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleReportThread()}
                    className="inline-flex items-center gap-1 text-[11px] text-slate-500 hover:text-danger cursor-pointer shrink-0 px-2 py-1 rounded hover:bg-white"
                  >
                    <Flag className="h-3.5 w-3.5" /> Report thread
                  </button>
                </div>

                {/* Thread Body + Composer (with image & design attachments) */}
                <div className="flex-1 min-h-0 flex flex-col p-3">
                  <ThreadPanel
                    conversationId={selectedId}
                    peerName={activePeerName}
                    allowDesignAttach={!isProRole}
                    placeholder="Write a message… (Enter to send, Shift+Enter for new line)"
                    onPeerLoaded={(peer) => setThreadPeer(peer)}
                    onSent={() => void loadConversations(false)}
                    onToast={setToast}
                  />
                </div>
              </>
            )}
          </Card>
        </div>
      )}
    </div>
  );
};
