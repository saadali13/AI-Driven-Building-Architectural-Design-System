import React, { useMemo, useState } from 'react';
import {
  BadgeCheck,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  MapPin,
  MessageSquare,
  RotateCcw,
  Send,
  Trash2,
  X,
} from 'lucide-react';
import { Badge, Button } from '../../design-system';
import { communityApi } from '../../services/communityApi';

export interface PendingPin {
  x_ft: number;
  y_ft: number;
  room_id?: string;
  room_name?: string;
}

interface PlanCommentsPanelProps {
  projectId: string;
  floorIdx: number;
  currentVersion?: number;
  comments: any[];
  myRole: 'owner' | 'reviewer';
  loading: boolean;
  error: string | null;
  pinMode: boolean;
  onTogglePinMode: () => void;
  pendingPin: PendingPin | null;
  onClearPin: () => void;
  hoveredCommentId: string | null;
  selectedCommentId: string | null;
  onHoverComment: (id: string | null) => void;
  onSelectComment: (c: any) => void;
  onRefresh: () => Promise<void>;
}

function formatRel(ts?: number | string | null): string {
  if (!ts) return '';
  const num = Number(ts);
  const ms = Number.isFinite(num) ? (num < 1e12 ? num * 1000 : num) : Date.parse(String(ts));
  if (!Number.isFinite(ms)) return '';
  const diff = Math.max(0, Math.floor((Date.now() - ms) / 1000));
  if (diff < 60) return 'just now';
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return new Date(ms).toLocaleDateString();
}

export const PlanCommentsPanel: React.FC<PlanCommentsPanelProps> = ({
  projectId,
  floorIdx,
  currentVersion,
  comments,
  myRole,
  loading,
  error,
  pinMode,
  onTogglePinMode,
  pendingPin,
  onClearPin,
  hoveredCommentId,
  selectedCommentId,
  onHoverComment,
  onSelectComment,
  onRefresh,
}) => {
  const [text, setText] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [replyOpenId, setReplyOpenId] = useState<string | null>(null);
  const [replyText, setReplyText] = useState('');
  const [replyBusy, setReplyBusy] = useState(false);
  const [showResolved, setShowResolved] = useState(false);
  const [busyActionId, setBusyActionId] = useState<string | null>(null);

  // Build threads: top-level + replies
  const { openThreads, resolvedThreads, pinNumberById } = useMemo(() => {
    const tops = comments.filter((c) => !c.parent_id);
    const repliesMap: Record<string, any[]> = {};
    for (const c of comments) {
      if (c.parent_id) {
        repliesMap[c.parent_id] = repliesMap[c.parent_id] || [];
        repliesMap[c.parent_id].push(c);
      }
    }
    const pinNums: Record<string, number> = {};
    let idx = 1;
    for (const t of tops) {
      if (t.pin) {
        pinNums[t.id] = idx++;
      }
    }
    const enriched = tops.map((t) => ({ ...t, replies: repliesMap[t.id] || [] }));
    return {
      openThreads: enriched.filter((t) => t.status !== 'resolved'),
      resolvedThreads: enriched.filter((t) => t.status === 'resolved'),
      pinNumberById: pinNums,
    };
  }, [comments]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!text.trim()) {
      setFormError('Write a comment first.');
      return;
    }
    setSubmitting(true);
    setFormError(null);
    try {
      await communityApi.addReviewComment({
        project_id: projectId,
        text: text.trim(),
        floor: floorIdx,
        x_ft: pendingPin?.x_ft,
        y_ft: pendingPin?.y_ft,
        room_id: pendingPin?.room_id,
        version: currentVersion,
      });
      setText('');
      onClearPin();
      await onRefresh();
    } catch (err: any) {
      setFormError(err?.message || 'Could not post comment.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleReply = async (parentId: string) => {
    if (!replyText.trim()) return;
    setReplyBusy(true);
    try {
      await communityApi.addReviewComment({
        project_id: projectId,
        text: replyText.trim(),
        parent_id: parentId,
        version: currentVersion,
      });
      setReplyText('');
      setReplyOpenId(null);
      await onRefresh();
    } catch (err: any) {
      setFormError(err?.message || 'Could not post reply.');
    } finally {
      setReplyBusy(false);
    }
  };

  const handleResolveToggle = async (c: any) => {
    setBusyActionId(c.id);
    try {
      await communityApi.resolveReviewComment(c.id, c.status === 'resolved');
      await onRefresh();
    } catch (err: any) {
      setFormError(err?.message || 'Could not update thread.');
    } finally {
      setBusyActionId(null);
    }
  };

  const handleDelete = async (id: string) => {
    setBusyActionId(id);
    try {
      await communityApi.deleteReviewComment(id);
      await onRefresh();
    } catch (err: any) {
      setFormError(err?.message || 'Could not delete comment.');
    } finally {
      setBusyActionId(null);
    }
  };

  if (error) {
    return (
      <div className="p-3 rounded-[8px] bg-red-50 border border-red-200 text-xs text-danger">
        {error}
      </div>
    );
  }

  const renderThread = (t: any) => {
    const isHovered = hoveredCommentId === t.id || selectedCommentId === t.id;
    const pinNum = pinNumberById[t.id];
    const canResolve = myRole === 'owner' || Boolean(t.mine);
    const isOlderVer =
      t.version && currentVersion && Number(t.version) > 0 && Number(t.version) !== Number(currentVersion);

    return (
      <div
        key={t.id}
        onMouseEnter={() => onHoverComment(t.id)}
        onMouseLeave={() => onHoverComment(null)}
        onClick={() => onSelectComment(t)}
        className={`p-2.5 rounded-[8px] border text-xs space-y-2 transition-colors ${
          isHovered
            ? 'border-accent bg-accent-soft/40'
            : t.status === 'resolved'
            ? 'border-line bg-paper/70 opacity-85'
            : 'border-line bg-white'
        }`}
      >
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-1.5 flex-wrap min-w-0">
            {pinNum !== undefined && (
              <span
                className={`inline-flex items-center justify-center w-5 h-5 rounded-full text-[10px] font-bold text-white shrink-0 ${
                  t.status === 'resolved' ? 'bg-slate-400' : 'bg-[#0F766E]'
                }`}
              >
                {pinNum}
              </span>
            )}
            <span className="font-semibold text-ink-900 truncate">{t.author?.name || 'User'}</span>
            {t.author?.verified && (
              <span title="Verified">
                <BadgeCheck className="h-3.5 w-3.5 text-accent shrink-0" />
              </span>
            )}
            {t.author?.role && <Badge tone="neutral">{t.author.role}</Badge>}
            {isOlderVer && <Badge tone="warning">v{t.version}</Badge>}
          </div>
          <span className="text-[10px] font-mono text-slate-400 shrink-0">{formatRel(t.created_at)}</span>
        </div>

        <p className="text-ink-900 whitespace-pre-wrap leading-relaxed">{t.text}</p>

        {t.pin && (
          <p className="text-[10px] font-mono text-slate-500">
            Floor {Number(t.floor ?? 0) + 1} · ({Number(t.pin.x_ft).toFixed(1)}&apos;, {Number(t.pin.y_ft).toFixed(1)}&apos;)
          </p>
        )}

        {/* Replies */}
        {Array.isArray(t.replies) && t.replies.length > 0 && (
          <div className="pl-2.5 border-l-2 border-line space-y-2 pt-1">
            {t.replies.map((r: any) => (
              <div key={r.id} className="space-y-0.5">
                <div className="flex items-center justify-between gap-1.5">
                  <div className="flex items-center gap-1 flex-wrap">
                    <span className="font-semibold text-ink-900 text-[11px]">{r.author?.name || 'User'}</span>
                    {r.author?.verified && <BadgeCheck className="h-3 w-3 text-accent" />}
                    {r.author?.role && <span className="text-[10px] text-slate-500">({r.author.role})</span>}
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="text-[10px] font-mono text-slate-400">{formatRel(r.created_at)}</span>
                    {r.mine && (
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          void handleDelete(r.id);
                        }}
                        aria-label="Delete reply"
                        className="text-slate-400 hover:text-danger cursor-pointer"
                      >
                        <Trash2 className="h-3 w-3" />
                      </button>
                    )}
                  </div>
                </div>
                <p className="text-[11px] text-ink-700 whitespace-pre-wrap">{r.text}</p>
              </div>
            ))}
          </div>
        )}

        {/* Actions */}
        <div className="flex items-center justify-between gap-2 pt-1 border-t border-line/60">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                setReplyOpenId(replyOpenId === t.id ? null : t.id);
                setReplyText('');
              }}
              className="text-[11px] font-medium text-accent hover:underline cursor-pointer"
            >
              Reply
            </button>
            {canResolve && (
              <button
                type="button"
                disabled={busyActionId === t.id}
                onClick={(e) => {
                  e.stopPropagation();
                  void handleResolveToggle(t);
                }}
                className="inline-flex items-center gap-1 text-[11px] font-medium text-ink-700 hover:text-ink-900 cursor-pointer"
              >
                {t.status === 'resolved' ? (
                  <>
                    <RotateCcw className="h-3 w-3" /> Reopen
                  </>
                ) : (
                  <>
                    <CheckCircle2 className="h-3 w-3 text-emerald-600" /> Resolve
                  </>
                )}
              </button>
            )}
          </div>
          {t.mine && (
            <button
              type="button"
              disabled={busyActionId === t.id}
              onClick={(e) => {
                e.stopPropagation();
                void handleDelete(t.id);
              }}
              className="inline-flex items-center gap-1 text-[11px] text-slate-400 hover:text-danger cursor-pointer"
            >
              <Trash2 className="h-3 w-3" /> Delete
            </button>
          )}
        </div>

        {replyOpenId === t.id && (
          <div className="flex gap-1.5 pt-1" onClick={(e) => e.stopPropagation()}>
            <input
              type="text"
              value={replyText}
              onChange={(e) => setReplyText(e.target.value)}
              placeholder="Write a reply…"
              className="flex-1 h-8 px-2.5 rounded-[6px] border border-line text-[11px]"
            />
            <Button
              size="sm"
              variant="primary"
              loading={replyBusy}
              onClick={() => void handleReply(t.id)}
            >
              Send
            </Button>
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="space-y-3 text-xs">
      {/* Composer */}
      <form onSubmit={handleAdd} className="space-y-2 p-2.5 rounded-[8px] bg-[#FAF8F5] border border-line">
        <div className="flex items-center justify-between gap-2">
          <span className="font-semibold text-ink-900">New review comment</span>
          <button
            type="button"
            onClick={onTogglePinMode}
            aria-pressed={pinMode}
            className={`inline-flex items-center gap-1 px-2 py-1 rounded-[6px] text-[11px] font-medium border cursor-pointer ${
              pinMode
                ? 'bg-accent text-white border-accent'
                : 'bg-white text-ink-700 border-line hover:text-ink-900'
            }`}
          >
            <MapPin className="h-3 w-3" />
            <span>{pinMode ? 'Click on plan…' : 'Pin on plan'}</span>
          </button>
        </div>

        {pendingPin && (
          <div className="flex items-center justify-between gap-2 px-2 py-1 rounded bg-emerald-50 border border-emerald-200 text-[11px] text-emerald-900">
            <span className="truncate">
              Pinned{pendingPin.room_name ? ` on ${pendingPin.room_name}` : ''} ({pendingPin.x_ft.toFixed(1)}&apos;,{' '}
              {pendingPin.y_ft.toFixed(1)}&apos;)
            </span>
            <button type="button" onClick={onClearPin} aria-label="Clear pin" className="hover:text-danger cursor-pointer">
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        <textarea
          rows={2}
          aria-label="Review comment"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Add architectural feedback or a note…"
          className="w-full p-2 rounded-[6px] border border-line bg-white text-xs"
        />

        {formError && <p className="text-[11px] text-danger">{formError}</p>}

        <Button
          type="submit"
          variant="primary"
          size="sm"
          className="w-full"
          loading={submitting}
          leftIcon={<Send className="h-3.5 w-3.5" />}
        >
          Post Comment
        </Button>
      </form>

      {/* Threads */}
      {loading && comments.length === 0 ? (
        <p className="text-[11px] text-slate-500">Loading comments…</p>
      ) : openThreads.length === 0 && resolvedThreads.length === 0 ? (
        <div className="text-center py-6 space-y-1 text-slate-500">
          <MessageSquare className="h-5 w-5 mx-auto text-slate-300" />
          <p className="font-medium text-ink-700">No comments yet</p>
          <p className="text-[11px]">Click &ldquo;Pin on plan&rdquo; to attach feedback to a room or wall.</p>
        </div>
      ) : (
        <div className="space-y-2.5">
          {openThreads.map(renderThread)}

          {resolvedThreads.length > 0 && (
            <div className="pt-2 border-t border-line space-y-2">
              <button
                type="button"
                onClick={() => setShowResolved((v) => !v)}
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-slate-600 hover:text-ink-900 cursor-pointer"
              >
                {showResolved ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
                <span>Resolved ({resolvedThreads.length})</span>
              </button>
              {showResolved && <div className="space-y-2">{resolvedThreads.map(renderThread)}</div>}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
