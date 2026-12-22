import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowUpRight,
  CheckCheck,
  ImagePlus,
  Layers,
  Send,
  X,
} from 'lucide-react';
import { motion, useReducedMotion } from 'motion/react';
import { Button } from '../../design-system';
import {
  CommunityApiError,
  communityApi,
  type MessageAttachment,
  type ThreadMessage,
} from '../../services/communityApi';
import { apiService } from '../../services/apiService';
import { emitMessagesUpdated } from '../../services/useUnreadMessages';
import { getProjectId, getProjectPlanImage, getProjectTitle } from '../homeowner/projectHelpers';

const MAX_MESSAGE_CHARS = 2000;
const MAX_IMAGES = 4;
const MAX_IMAGE_BYTES = 5 * 1024 * 1024;
const ALLOWED_MIMES = new Set(['image/jpeg', 'image/png', 'image/webp']);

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

interface PendingImage {
  id: string;
  name: string;
  mime: string;
  data_base64: string;
  previewUrl: string;
}

interface PendingDesign {
  project_id: string;
  title: string;
  version: number;
  plan_image: string | null;
}

export interface ThreadPanelProps {
  conversationId: string | number | null;
  listingId?: string | number;
  projectId?: string;
  peerName: string;
  projects?: any[] | null;
  allowDesignAttach?: boolean;
  starters?: string[];
  placeholder?: string;
  compact?: boolean;
  autoFocus?: boolean;
  onConversationCreated?: (cid: string | number) => void;
  onSent?: () => void;
  onToast?: (t: { type: 'success' | 'error'; msg: string }) => void;
  onPeerLoaded?: (peer: any) => void;
}

export const ThreadPanel: React.FC<ThreadPanelProps> = ({
  conversationId,
  listingId,
  projectId,
  peerName,
  projects: propProjects,
  allowDesignAttach = true,
  starters,
  placeholder = 'Write a message…',
  compact = false,
  autoFocus = false,
  onConversationCreated,
  onSent,
  onToast,
  onPeerLoaded,
}) => {
  const reducedMotion = useReducedMotion();
  const [messages, setMessages] = useState<ThreadMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const [text, setText] = useState('');
  const [sending, setSending] = useState(false);
  const [warning, setWarning] = useState<string | null>(null);
  const [pendingImages, setPendingImages] = useState<PendingImage[]>([]);
  const [pendingDesign, setPendingDesign] = useState<PendingDesign | null>(null);
  const [designPickerOpen, setDesignPickerOpen] = useState(false);
  const [localProjects, setLocalProjects] = useState<any[] | null>(propProjects ?? null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (propProjects !== undefined) setLocalProjects(propProjects);
  }, [propProjects]);

  const loadThread = useCallback(
    async (showSpinner = false) => {
      if (!conversationId) {
        setMessages([]);
        return;
      }
      if (showSpinner) setLoading(true);
      try {
        const res = await communityApi.getThread(conversationId);
        setMessages(res.messages || []);
        if (res.with && onPeerLoaded) onPeerLoaded(res.with);
        emitMessagesUpdated();
      } catch (err: any) {
        if (showSpinner && onToast) {
          onToast({ type: 'error', msg: err?.message || 'Could not load conversation.' });
        }
      } finally {
        if (showSpinner) setLoading(false);
      }
    },
    [conversationId, onPeerLoaded, onToast]
  );

  // Initial load + 15s polling while tab is visible
  useEffect(() => {
    void loadThread(true);
    if (!conversationId) return;
    const poll = () => {
      if (document.visibilityState === 'visible') void loadThread(false);
    };
    const timer = window.setInterval(poll, 15_000);
    const onVis = () => {
      if (document.visibilityState === 'visible') void loadThread(false);
    };
    document.addEventListener('visibilitychange', onVis);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener('visibilitychange', onVis);
    };
  }, [conversationId, loadThread]);

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ behavior: reducedMotion ? 'auto' : 'smooth' });
  }, [messages.length, reducedMotion]);

  const openDesignPicker = async () => {
    setDesignPickerOpen((v) => !v);
    if (localProjects === null) {
      try {
        const list = await apiService.getProjects();
        setLocalProjects(Array.isArray(list) ? list : []);
      } catch {
        setLocalProjects([]);
      }
    }
  };

  const handleFiles = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const room = MAX_IMAGES - pendingImages.length;
    if (room <= 0) {
      onToast?.({ type: 'error', msg: `You can attach up to ${MAX_IMAGES} images per message.` });
      return;
    }
    const picked = Array.from(files).slice(0, room);
    const next: PendingImage[] = [];
    for (const file of picked) {
      if (!ALLOWED_MIMES.has(file.type)) {
        onToast?.({ type: 'error', msg: `${file.name}: please upload a JPG, PNG or WEBP image.` });
        continue;
      }
      if (file.size > MAX_IMAGE_BYTES) {
        onToast?.({ type: 'error', msg: `${file.name}: each image must be under 5 MB.` });
        continue;
      }
      const dataUrl = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result || ''));
        reader.onerror = () => reject(new Error('Could not read file'));
        reader.readAsDataURL(file);
      });
      const b64 = dataUrl.includes(',') ? dataUrl.split(',', 2)[1] : dataUrl;
      next.push({
        id: `${Date.now()}-${Math.random().toString(36).slice(2)}`,
        name: file.name,
        mime: file.type,
        data_base64: b64,
        previewUrl: dataUrl,
      });
    }
    if (next.length > 0) setPendingImages((prev) => [...prev, ...next]);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleSend = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    const trimmed = text.trim();
    const hasAtts = pendingImages.length > 0 || pendingDesign !== null;
    if ((!trimmed && !hasAtts) || sending || (!conversationId && !listingId && !projectId)) return;

    const tempId = `opt-${Date.now()}`;
    const optimisticMsg: ThreadMessage = {
      id: tempId,
      text: trimmed,
      mine: true,
      created_at: new Date().toISOString(),
    };
    const prevText = text;
    setMessages((prev) => [...prev, optimisticMsg]);
    setText('');
    setSending(true);
    setWarning(null);
    try {
      const attachments: Array<
        | { kind: 'image'; mime: string; data_base64: string; name?: string }
        | { kind: 'design'; project_id: string }
      > = [
        ...pendingImages.map((img) => ({
          kind: 'image' as const,
          mime: img.mime,
          data_base64: img.data_base64,
          name: img.name,
        })),
        ...(pendingDesign ? [{ kind: 'design' as const, project_id: pendingDesign.project_id }] : []),
      ];

      const res = await communityApi.sendMessage({
        ...(conversationId ? { conversation_id: conversationId } : listingId ? { listing_id: listingId } : { project_id: projectId }),
        text: trimmed,
        ...(attachments.length > 0 ? { attachments } : {}),
      });

      setPendingImages([]);
      setPendingDesign(null);
      setDesignPickerOpen(false);
      if (res.warning) setWarning(res.warning);
      if (res.conversation_id && !conversationId) {
        onConversationCreated?.(res.conversation_id);
      } else {
        await loadThread(false);
      }
      onSent?.();
      emitMessagesUpdated();
    } catch (err: any) {
      setMessages((prev) => prev.filter((m) => m.id !== tempId));
      setText(prevText);
      const msg = err instanceof CommunityApiError ? err.message : err?.message || 'Could not send message.';
      onToast?.({ type: 'error', msg });
    } finally {
      setSending(false);
    }
  };

  // Index of the last message sent by me (for "Seen" indicator)
  let lastMineIdx = -1;
  for (let i = messages.length - 1; i >= 0; i -= 1) {
    if (messages[i].mine) {
      lastMineIdx = i;
      break;
    }
  }

  return (
    <div className="flex flex-col min-h-0 h-full">
      {/* Thread messages */}
      <div
        className={`flex-1 overflow-y-auto space-y-3 bg-[var(--bg)]/60 ${
          compact ? 'p-3 max-h-[320px] min-h-[160px] rounded-xl border border-[var(--border)]' : 'p-4'
        }`}
      >
        {loading && messages.length === 0 ? (
          <div className="space-y-2 py-4" aria-busy="true">
            <div className="h-9 w-2/3 rounded-xl bg-[var(--surface)] animate-pulse" />
            <div className="h-9 w-1/2 ml-auto rounded-xl bg-[var(--primary-soft)] animate-pulse" />
          </div>
        ) : messages.length === 0 ? (
          <div className="py-6 text-center space-y-1">
            <p className="text-xs font-medium text-ink-900">Start a conversation with {peerName}</p>
            <p className="text-[11px] text-[var(--text-2)]">
              Messages stay on ArchiCraft. Your phone number and email are not shared.
            </p>
          </div>
        ) : (
          messages.map((m, idx) => {
            const prevDay = idx > 0 ? dayKey(messages[idx - 1].created_at) : '';
            const curDay = dayKey(m.created_at);
            const showDay = curDay && curDay !== prevDay;
            const mine = Boolean(m.mine);
            const atts: MessageAttachment[] = Array.isArray(m.attachments) ? m.attachments : [];

            return (
              <React.Fragment key={String(m.id)}>
                {showDay && (
                  <div className="flex items-center gap-2 py-1">
                    <div className="flex-1 h-px bg-[var(--border)]" />
                    <span className="text-[10px] font-semibold uppercase tracking-wider text-[var(--text-2)] px-2">
                      {formatDayLabel(m.created_at)}
                    </span>
                    <div className="flex-1 h-px bg-[var(--border)]" />
                  </div>
                )}
                <motion.div
                  initial={reducedMotion ? undefined : { opacity: 0, y: 6 }}
                  animate={reducedMotion ? undefined : { opacity: 1, y: 0 }}
                  transition={reducedMotion ? { duration: 0 } : { duration: 0.16, ease: [0.23, 1, 0.32, 1] }}
                  className={`flex flex-col ${mine ? 'items-end' : 'items-start'}`}
                >
                  <div
                    className={`max-w-[85%] rounded-2xl px-3.5 py-2 text-xs shadow-xs space-y-2 ${
                      mine
                        ? 'bg-[var(--primary)] text-white rounded-br-sm'
                        : 'bg-[var(--surface)] border border-[var(--border)] text-ink-900 rounded-bl-sm'
                    } ${m.hidden ? 'italic opacity-75' : ''}`}
                  >
                    {m.text && <p className="whitespace-pre-wrap break-words leading-relaxed">{m.text}</p>}

                    {atts.length > 0 && (
                      <div className="space-y-1.5">
                        {atts.map((att) =>
                          att.kind === 'image' && att.url ? (
                            <a
                              key={att.id}
                              href={att.url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="block rounded-lg overflow-hidden border border-black/10 bg-black/5"
                            >
                              <img
                                src={att.url}
                                alt="Message attachment"
                                loading="lazy"
                                className="max-h-48 w-auto object-cover"
                              />
                            </a>
                          ) : att.kind === 'design' && att.project_id ? (
                            <div
                              key={att.id}
                              className={`flex items-center gap-2.5 rounded-xl p-2 border ${
                                mine
                                  ? 'bg-white/10 border-white/20 text-white'
                                  : 'bg-[var(--bg)] border-[var(--border)] text-ink-900'
                              }`}
                            >
                              <div className="h-11 w-11 rounded-lg overflow-hidden bg-white/80 border border-black/10 shrink-0 flex items-center justify-center">
                                {att.plan_image ? (
                                  <img src={att.plan_image} alt="" className="h-full w-full object-cover" />
                                ) : (
                                  <Layers className="h-4 w-4 text-slate-500" aria-hidden="true" />
                                )}
                              </div>
                              <div className="min-w-0 flex-1">
                                <p className="text-xs font-semibold truncate">{att.title || 'Design'}</p>
                                <p className={`text-[10px] ${mine ? 'text-white/80' : 'text-[var(--text-2)]'}`}>
                                  Version {att.version || 1}
                                </p>
                              </div>
                              <Link
                                to={`/app/homeowner/workspace/${encodeURIComponent(att.project_id)}`}
                                className={`inline-flex items-center gap-0.5 text-[11px] font-semibold shrink-0 px-2 py-1 rounded-lg ${
                                  mine
                                    ? 'bg-white text-ink-900 hover:bg-white/90'
                                    : 'bg-[var(--primary)] text-white hover:opacity-90'
                                }`}
                              >
                                Open design <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
                              </Link>
                            </div>
                          ) : null
                        )}
                      </div>
                    )}

                    <div className={`flex items-center gap-1.5 text-[10px] ${mine ? 'text-white/75 justify-end' : 'text-[var(--text-2)]'}`}>
                      <span>{formatMessageTime(m.created_at)}</span>
                      {mine && idx === lastMineIdx && m.seen && (
                        <span className="inline-flex items-center gap-0.5 font-medium" title="Seen">
                          <CheckCheck className="h-3 w-3" aria-hidden="true" /> Seen
                        </span>
                      )}
                    </div>
                  </div>
                </motion.div>
              </React.Fragment>
            );
          })
        )}
        <div ref={endRef} />
      </div>

      {/* Starters */}
      {starters && starters.length > 0 && messages.length === 0 && (
        <div className="flex flex-wrap gap-1.5 pt-2">
          {starters.map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => setText(s)}
              className="text-left text-xs px-2.5 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] text-ink-900 hover:border-[var(--primary)] cursor-pointer transition-colors"
            >
              {s}
            </button>
          ))}
        </div>
      )}

      {/* Safety warning */}
      {warning && (
        <div
          role="status"
          className="mt-2 px-3 py-2 bg-amber-50 border border-amber-200 rounded-xl flex items-start gap-2 text-[11px] text-amber-900"
        >
          <AlertTriangle className="h-3.5 w-3.5 text-amber-600 shrink-0 mt-0.5" aria-hidden="true" />
          <span className="flex-1">{warning}</span>
          <button
            type="button"
            onClick={() => setWarning(null)}
            className="text-amber-700 hover:underline font-medium shrink-0 cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Pending attachments preview */}
      {(pendingImages.length > 0 || pendingDesign) && (
        <div className="pt-2 flex flex-wrap gap-2">
          {pendingImages.map((img) => (
            <div key={img.id} className="relative h-14 w-14 rounded-lg overflow-hidden border border-[var(--border)] bg-[var(--surface)]">
              <img src={img.previewUrl} alt={img.name} className="h-full w-full object-cover" />
              <button
                type="button"
                aria-label={`Remove ${img.name}`}
                onClick={() => setPendingImages((prev) => prev.filter((x) => x.id !== img.id))}
                className="absolute top-0.5 right-0.5 h-5 w-5 rounded-full bg-ink-900/80 text-white flex items-center justify-center hover:bg-ink-900 cursor-pointer"
              >
                <X className="h-3 w-3" />
              </button>
            </div>
          ))}
          {pendingDesign && (
            <div className="flex items-center gap-2 rounded-lg border border-[var(--primary)] bg-[var(--surface)] px-2.5 py-1.5 text-xs">
              <Layers className="h-3.5 w-3.5 text-[var(--primary)] shrink-0" aria-hidden="true" />
              <span className="font-medium text-ink-900 max-w-[160px] truncate">{pendingDesign.title}</span>
              <button
                type="button"
                aria-label="Remove attached design"
                onClick={() => setPendingDesign(null)}
                className="text-[var(--text-2)] hover:text-ink-900 cursor-pointer"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}
        </div>
      )}

      {/* Design picker popover */}
      {designPickerOpen && (
        <div className="mt-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-2.5 space-y-2 shadow-md">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-ink-900">Attach a design (grants read-only review access)</span>
            <button
              type="button"
              onClick={() => setDesignPickerOpen(false)}
              className="text-xs text-[var(--text-2)] hover:text-ink-900 cursor-pointer"
            >
              Close
            </button>
          </div>
          {localProjects === null ? (
            <p className="text-xs text-[var(--text-2)] py-2">Loading your designs…</p>
          ) : localProjects.length === 0 ? (
            <p className="text-xs text-[var(--text-2)] py-2">You have no designs yet.</p>
          ) : (
            <div className="max-h-40 overflow-y-auto space-y-1.5">
              {localProjects.map((p) => {
                const pid = getProjectId(p);
                const img = getProjectPlanImage(p);
                const title = getProjectTitle(p);
                const ver = Number(p.version || p.latest_version || 1);
                return (
                  <button
                    key={pid}
                    type="button"
                    onClick={() => {
                      setPendingDesign({ project_id: pid, title, version: ver, plan_image: img || null });
                      setDesignPickerOpen(false);
                    }}
                    className="w-full flex items-center gap-2.5 p-1.5 rounded-lg border border-[var(--border)] hover:border-[var(--primary)] bg-[var(--bg)]/50 text-left cursor-pointer"
                  >
                    <div className="h-9 w-9 rounded bg-white border border-[var(--border)] overflow-hidden shrink-0">
                      {img ? <img src={img} alt="" className="h-full w-full object-cover" /> : null}
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-medium text-ink-900 truncate">{title}</p>
                      <p className="text-[10px] text-[var(--text-2)]">Version {ver}</p>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Composer */}
      <form onSubmit={(e) => void handleSend(e)} className="pt-2 space-y-1.5">
        <div className="flex items-end gap-2">
          <div className="flex-1 relative">
            <label htmlFor="thread-composer" className="sr-only">
              Message {peerName}
            </label>
            <textarea
              id="thread-composer"
              rows={compact ? 2 : 2}
              maxLength={MAX_MESSAGE_CHARS}
              autoFocus={autoFocus}
              value={text}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  void handleSend();
                }
              }}
              placeholder={placeholder}
              className="w-full p-2.5 rounded-xl border border-[var(--border)] bg-[var(--surface)] text-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)] resize-none"
            />
          </div>
          <Button
            type="submit"
            variant="primary"
            size="sm"
            loading={sending}
            disabled={(!text.trim() && pendingImages.length === 0 && !pendingDesign) || sending}
            leftIcon={<Send className="h-3.5 w-3.5" />}
            className="h-10 shrink-0"
          >
            {sending ? 'Sending…' : 'Send'}
          </Button>
        </div>

        <div className="flex items-center justify-between gap-2 text-[11px] text-[var(--text-2)]">
          <div className="flex items-center gap-1.5">
            <input
              ref={fileInputRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              className="hidden"
              onChange={(e) => void handleFiles(e.target.files)}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] text-ink-900 hover:border-[var(--primary)] cursor-pointer transition-colors min-h-[32px]"
            >
              <ImagePlus className="h-3.5 w-3.5" aria-hidden="true" /> Attach image
            </button>
            {allowDesignAttach && (
              <button
                type="button"
                onClick={() => void openDesignPicker()}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] text-ink-900 hover:border-[var(--primary)] cursor-pointer transition-colors min-h-[32px]"
              >
                <Layers className="h-3.5 w-3.5" aria-hidden="true" /> Attach design
              </button>
            )}
          </div>
          <span className="tabular-nums">
            {text.length}/{MAX_MESSAGE_CHARS}
          </span>
        </div>
      </form>
    </div>
  );
};
