import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { Sparkles, X, RotateCcw, Send, Wand2, Layers, AlertCircle, CheckCircle2, User } from 'lucide-react';
import { Badge, Button } from '../../design-system';
import { apiService, type LayoutOptionItem } from '../../services/apiService';
import { LayoutOptionsPicker } from '../homeowner/LayoutOptionsPicker';
import { PromptImproveBox, PromptImproveAssistData } from '../../components/ui/PromptImproveBox';

/* Refine / New layouts: one centred dialog with the project's change history shown as a conversation.
   History = the saved versions of the project (each keeps the user's own request) + this session's attempts
   that did not create a version (errors, questions). */

const QUICK_CHIPS = [
  'Bigger kitchen',
  'Add a guest room on ground floor',
  'Move stairs to the side',
  'Larger car porch',
  'More windows in bedrooms',
];

/** "give me another layout" typed in the refine box is a request for new layouts, not an edit of this one */
const WANTS_LAYOUTS = /\b(new|different|another|other|change (?:the |my )?(?:whole |complete |full )?|naya|dusra|doosra)\s*(?:type of |kind of )?(?:layouts?|floor ?plans?|plans?|naksha|designs?|options?)\b/i;

type Tab = 'refine' | 'variation';

interface VersionRow {
  version: number;
  source?: string;
  summary?: string;
  request_text?: string;
  created_at?: number;
}

interface HistoryItem {
  key: string;
  user: string;
  reply: string;
  tone: 'ok' | 'error' | 'info';
  version?: number;
  at?: number;
  kind: Tab | 'other';
}

const SOURCE_USER_TEXT: Record<string, string> = {
  regenerate_variant: 'Create a new variation of this design',
  front_change: 'Change the front elevation style',
  site_choice: 'Chose an option',
  fix_error: 'Fix the reported problem',
};

function versionToItem(v: VersionRow): HistoryItem | null {
  const src = String(v.source || '');
  if (src === 'generate' || !v.version) {
    return {
      key: `v${v.version}`, user: 'Design my house from the brief', reply: `Version ${v.version}: first design created.`,
      tone: 'ok', version: v.version, at: v.created_at, kind: 'other',
    };
  }
  const isVariation = src === 'regenerate_variant';
  const user = (v.request_text || '').trim()
    || (src === 'site_choice' && v.summary ? `Chose: ${v.summary}` : '')
    || SOURCE_USER_TEXT[src] || 'Change the design';
  const reply = isVariation
    ? `Version ${v.version}: a new layout of the same brief.`
    : `Version ${v.version}: ${(v.summary || 'change applied').replace(/^A new layout of the brief with your request: /, 'new layout with your request: ')}`;
  return { key: `v${v.version}`, user, reply, tone: 'ok', version: v.version, at: v.created_at,
    kind: isVariation ? 'variation' : src === 'front_change' ? 'other' : 'refine' };
}

const fmtTime = (t?: number) => {
  if (!t) return '';
  const d = new Date(t * 1000);
  return d.toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
};

interface DialogProps {
  open: boolean;
  onClose: () => void;
  projectId?: string;
  currentVersion?: number;
  busy: boolean;
  error?: string | null;
  questions?: Array<{ id: string; question: string; options?: Array<{ id: string; label: string }> }> | null;
  initialTab: Tab;
  onSubmit?: (text: string) => void;
  onAnswerChoice?: (questionId: string, optionId: string, label: string) => void;
  onVariation?: (note?: string, layoutOptionId?: string) => void;
  onSwitchTab?: (tab: Tab) => void;
  brief?: string;
}

const DesignChangeDialog: React.FC<DialogProps> = ({
  open, onClose, projectId, currentVersion, busy, error, questions, initialTab,
  onSubmit, onAnswerChoice, onVariation, onSwitchTab, brief,
}) => {
  const reduced = useReducedMotion();
  const [tab, setTab] = useState<Tab>(initialTab);
  const [text, setText] = useState('');
  const [varText, setVarText] = useState('');
  const [assistData, setAssistData] = useState<PromptImproveAssistData | null>(null);
  const [assistBusy, setAssistBusy] = useState(false);
  const [assistError, setAssistError] = useState<string | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [session, setSession] = useState<HistoryItem[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [pending, setPending] = useState<{ text: string; kind: Tab } | null>(null);
  const wasBusy = useRef(false);
  const listRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => { if (open) setTab(initialTab); }, [open, initialTab]);

  const loadHistory = useCallback(async () => {
    if (!projectId || projectId === 'active') return;
    setLoadingHistory(true);
    try {
      const rows: VersionRow[] = await apiService.getProjectVersions(projectId);
      setHistory(rows.map(versionToItem).filter(Boolean) as HistoryItem[]);
    } catch {
      // history is a convenience: the dialog still works without it
    } finally {
      setLoadingHistory(false);
    }
  }, [projectId]);

  useEffect(() => { if (open) void loadHistory(); }, [open, loadHistory, currentVersion]);

  // when a request finishes: keep failures in this session's history, reload saved versions
  useEffect(() => {
    if (wasBusy.current && !busy && pending) {
      if (error) {
        setSession((s) => [...s, { key: `s${Date.now()}`, user: pending.text, reply: error, tone: 'error', kind: pending.kind, at: Date.now() / 1000 }]);
      } else if (questions && questions.length) {
        setSession((s) => [...s, { key: `s${Date.now()}`, user: pending.text, reply: questions.some((x) => x.options?.length) ? 'I need one decision before I can apply this. Choose an option below.' : 'I did not change the design. The reason is below; ask for it another way, or for one change at a time.', tone: 'info', kind: pending.kind, at: Date.now() / 1000 }]);
      }
      setPending(null);
      void loadHistory();
    }
    wasBusy.current = busy;
  }, [busy, error, questions, pending, loadHistory]);

  useEffect(() => {
    if (!open) return;
    const handleKey = (e: KeyboardEvent) => { if (e.key === 'Escape' && !busy) onClose(); };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [open, busy, onClose]);

  useEffect(() => {
    listRef.current?.scrollTo?.({ top: listRef.current.scrollHeight, behavior: reduced ? 'auto' : 'smooth' });
  }, [history, session, pending, questions, reduced]);

  useEffect(() => { if (open && tab === 'refine') window.setTimeout(() => inputRef.current?.focus(), 120); }, [open, tab]);

  const items = [...history, ...session].sort((a, b) => (a.at || 0) - (b.at || 0));
  // three checked layouts to choose from, planned when the client asks for a new layout
  const [opts, setOpts] = useState<LayoutOptionItem[]>([]);
  const [optsBusy, setOptsBusy] = useState(false);
  const [optsError, setOptsError] = useState<string | null>(null);
  const optSeq = useRef(0);
  const shown = useRef<string[]>([]);
  const optNote = useRef('');
  const loadLayouts = useCallback(async (note: string) => {
    const base = (brief || '').trim();
    if (!base) return;
    const mine = ++optSeq.current;
    optNote.current = note;
    setOptsBusy(true);
    setOptsError(null);
    try {
      const res = await apiService.getLayoutOptions({
        prompt: note ? `${base.replace(/[.\s]+$/, '')}. ${note}` : base,
        max_options: 3,
        ...(shown.current.length ? { exclude_keys: shown.current } : {}),
      });
      if (mine !== optSeq.current) return;
      const got = Array.isArray(res?.options) ? res.options : [];
      if (got.length) {
        shown.current = [...shown.current, ...got.map((o) => o.key || '').filter(Boolean)].slice(-40);
        setOpts(got);
      } else {
        setOptsError(String((res as any)?.message || 'No other layout passes the checks for this brief.'));
      }
    } catch (e: any) {
      if (mine === optSeq.current) setOptsError(e?.message || 'The layouts could not be planned. Please try again.');
    } finally {
      if (mine === optSeq.current) setOptsBusy(false);
    }
  }, [brief]);

  useEffect(() => {
    if (open && tab === 'variation' && brief && !opts.length && !optsBusy && !optsError) void loadLayouts(varText.trim());
    // planned once when the tab opens; the client asks for more with the button
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, tab, brief]);
  useEffect(() => {
    if (open) return;
    optSeq.current++;
    shown.current = [];
    setOpts([]);
    setOptsBusy(false);
    setOptsError(null);
  }, [open]);

  const pickLayout = (variantIdx: number) => {
    const o = opts.find((x) => x.variant_index === variantIdx);
    if (!o || busy || !onVariation) return;
    setPending({ text: `Build ${o.label}`, kind: 'variation' });
    onVariation(optNote.current || undefined, o.option_id);
  };

  const canRefine = Boolean(onSubmit);
  const canVary = Boolean(onVariation);
  const showTabs = canRefine && canVary || Boolean(onSwitchTab);

  const switchTab = (t: Tab) => {
    if (t === tab) return;
    if ((t === 'refine' && !canRefine) || (t === 'variation' && !canVary)) { onSwitchTab?.(t); return; }
    setTab(t);
  };

  const submitRefine = (e?: React.FormEvent) => {
    e?.preventDefault();
    const t = text.trim();
    if (!t || busy || !onSubmit) return;
    setAssistData(null);
    setAssistError(null);
    if (WANTS_LAYOUTS.test(t) && (canVary || onSwitchTab)) {
      setText('');
      if (canVary) {
        setVarText(t);
        setTab('variation');
        void loadLayouts(t);
      } else {
        onSwitchTab?.('variation');
      }
      return;
    }
    setPending({ text: t, kind: 'refine' });
    setText('');
    onSubmit(t);
  };
  const runVariation = () => {
    if (busy || !onVariation) return;
    const note = varText.trim();
    setAssistData(null);
    setAssistError(null);
    setPending({ text: note || 'Create a new variation of this design', kind: 'variation' });
    onVariation(note || undefined);
  };
  const runImproveAssist = async (mode: 'refine' | 'variation') => {
    const raw = (mode === 'refine' ? text : varText).trim();
    if (!raw || assistBusy || busy) return;
    setAssistBusy(true);
    setAssistError(null);
    try {
      const res = await apiService.improvePrompt(raw, { mode, brief });
      setAssistData(res);
    } catch (e: any) {
      setAssistError(String(e?.message || 'Could not improve your text.'));
    } finally {
      setAssistBusy(false);
    }
  };

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={reduced ? undefined : { opacity: 0 }}
          animate={reduced ? undefined : { opacity: 1 }}
          exit={reduced ? undefined : { opacity: 0 }}
          transition={{ duration: 0.18 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink-900/50 p-3 sm:p-6 backdrop-blur-[2px]"
          role="dialog"
          aria-modal="true"
          aria-labelledby="design-change-title"
          onClick={(e) => { if (e.target === e.currentTarget && !busy) onClose(); }}
        >
          <motion.div
            initial={reduced ? undefined : { opacity: 0, y: 16, scale: 0.98 }}
            animate={reduced ? undefined : { opacity: 1, y: 0, scale: 1 }}
            exit={reduced ? undefined : { opacity: 0, y: 12, scale: 0.98 }}
            transition={reduced ? { duration: 0 } : { type: 'spring', stiffness: 380, damping: 32 }}
            className={`w-full ${tab === 'variation' ? 'max-w-5xl' : 'max-w-2xl'} h-[min(92dvh,820px)] flex flex-col rounded-2xl bg-white shadow-2xl border border-line overflow-hidden`}
          >
            {/* header */}
            <div className="flex items-center justify-between gap-3 px-5 pt-4 pb-3 border-b border-line">
              <div className="flex items-center gap-2.5 min-w-0">
                <span className="h-8 w-8 shrink-0 rounded-lg bg-accent-soft text-accent grid place-items-center">
                  <Sparkles className="h-4 w-4" />
                </span>
                <div className="min-w-0">
                  <h2 id="design-change-title" className="text-sm font-bold text-ink-900 leading-tight">Change your design</h2>
                  <p className="text-[11px] text-slate-500 leading-tight">Every change is saved as a new version. Earlier versions stay in history.</p>
                </div>
                {currentVersion ? <Badge tone="ink">v{currentVersion}</Badge> : null}
              </div>
              <button type="button" onClick={onClose} disabled={busy} aria-label="Close"
                className="p-1.5 rounded-lg hover:bg-paper text-slate-500 hover:text-ink-900 cursor-pointer disabled:opacity-40">
                <X className="h-4 w-4" />
              </button>
            </div>

            {showTabs && (
              <div className="px-5 pt-3">
                <div role="tablist" aria-label="Type of change" className="inline-flex rounded-xl bg-paper p-1 border border-line">
                  {([['refine', 'Refine design', Wand2], ['variation', 'New layouts', Layers]] as const).map(([k, label, Icon]) => (
                    <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => switchTab(k)} disabled={busy}
                      className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer disabled:cursor-not-allowed ${tab === k ? 'bg-white text-ink-900 shadow-sm' : 'text-slate-500 hover:text-ink-900'}`}>
                      <Icon className="h-3.5 w-3.5" />{label}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* conversation */}
            <div ref={listRef} className="flex-1 overflow-y-auto px-5 py-4 space-y-4" aria-live="polite">
              {tab === 'variation' && !pending && (
                <LayoutOptionsPicker
                  title="Choose a new layout"
                  subtitle="Each one passed the setback and room checks. The one you pick becomes the next version, and this version stays in history."
                  options={opts}
                  selectedVariant={-1}
                  onSelectVariant={pickLayout}
                  loading={optsBusy}
                  error={optsError}
                  onRetry={() => void loadLayouts(varText.trim())}
                  disabled={busy}
                />
              )}
              {tab === 'refine' && loadingHistory && items.length === 0 && (
                <p className="text-xs text-slate-500 text-center py-6">Loading your change history…</p>
              )}
              {tab === 'refine' && !loadingHistory && items.length === 0 && !pending && (
                <div className="text-center py-8 space-y-1.5">
                  <p className="text-sm font-semibold text-ink-900">No changes yet</p>
                  <p className="text-xs text-slate-500">
                    Describe a change below, for example "make the kitchen 1 ft longer".
                  </p>
                </div>
              )}
              {tab === 'refine' && items.map((it) => (
                <div key={it.key} className="space-y-1.5">
                  <div className="flex justify-end">
                    <div className="max-w-[85%] rounded-2xl rounded-br-md bg-ink-900 text-white px-3.5 py-2 text-xs leading-relaxed whitespace-pre-wrap break-words">
                      {it.user}
                    </div>
                  </div>
                  <div className="flex items-start gap-2">
                    <span className={`mt-0.5 h-6 w-6 shrink-0 rounded-full grid place-items-center ${it.tone === 'error' ? 'bg-red-50 text-danger' : it.tone === 'info' ? 'bg-amber-50 text-amber-600' : 'bg-accent-soft text-accent'}`}>
                      {it.tone === 'error' ? <AlertCircle className="h-3.5 w-3.5" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
                    </span>
                    <div className={`max-w-[85%] rounded-2xl rounded-tl-md px-3.5 py-2 text-xs leading-relaxed whitespace-pre-wrap break-words border ${it.tone === 'error' ? 'bg-red-50 border-red-200 text-danger' : it.tone === 'info' ? 'bg-amber-50 border-amber-200 text-ink-900' : 'bg-paper border-line text-ink-900'}`}>
                      {it.reply}
                      {it.at ? <span className="block mt-1 text-[10px] text-slate-400">{fmtTime(it.at)}</span> : null}
                    </div>
                  </div>
                </div>
              ))}
              {pending && (
                <div className="space-y-1.5">
                  <div className="flex justify-end">
                    <div className="max-w-[85%] rounded-2xl rounded-br-md bg-ink-900 text-white px-3.5 py-2 text-xs whitespace-pre-wrap break-words">{pending.text}</div>
                  </div>
                  <div className="flex items-center gap-2 text-xs text-slate-500 pl-1">
                    <span className="inline-flex gap-1" aria-hidden="true">
                      <span className="h-1.5 w-1.5 rounded-full bg-accent animate-bounce" />
                      <span className="h-1.5 w-1.5 rounded-full bg-accent animate-bounce [animation-delay:120ms]" />
                      <span className="h-1.5 w-1.5 rounded-full bg-accent animate-bounce [animation-delay:240ms]" />
                    </span>
                    Designing and checking the new version…
                  </div>
                </div>
              )}
              {questions && questions.length > 0 && !busy && (
                <div className="space-y-2.5">
                  {questions.map((q) => {
                    const opts = Array.isArray(q.options) ? q.options : [];
                    return (
                      <div key={q.id} className="rounded-xl bg-amber-50 border border-amber-200 p-3 space-y-2">
                        <p className="text-xs text-ink-900 whitespace-pre-wrap break-words">{q.question}</p>
                        {opts.length > 0 && (
                          <div className="grid gap-1.5">
                            {opts.map((opt) => (
                              <button key={opt.id} type="button" disabled={busy || !onAnswerChoice}
                                onClick={() => { setPending({ text: `Chose: ${opt.label}`, kind: 'refine' }); onAnswerChoice?.(q.id, opt.id, opt.label); }}
                                className="w-full text-left px-3 py-2 rounded-lg border border-line bg-white hover:border-accent hover:bg-accent-soft/40 text-xs font-medium text-ink-900 cursor-pointer disabled:opacity-50">
                                {opt.label}
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* composer */}
            <div className="border-t border-line bg-white px-5 py-4">
              {tab === 'refine' ? (
                <form onSubmit={submitRefine} className="space-y-2.5">
                  <div className="flex flex-wrap gap-1.5">
                    {QUICK_CHIPS.map((chip) => (
                      <button key={chip} type="button" disabled={busy} onClick={() => { setText(chip); inputRef.current?.focus(); }}
                        className="px-2.5 py-1 rounded-full border border-line bg-paper hover:border-accent hover:bg-accent-soft/50 text-[11px] text-ink-900 cursor-pointer disabled:opacity-50">
                        {chip}
                      </button>
                    ))}
                  </div>
                  {(assistData || assistError) && (
                    <PromptImproveBox
                      data={assistData}
                      error={assistError}
                      onSelect={(optText) => {
                        setText(optText);
                        setAssistData(null);
                        setAssistError(null);
                        inputRef.current?.focus();
                      }}
                      onDismiss={() => {
                        setAssistData(null);
                        setAssistError(null);
                      }}
                    />
                  )}
                  <div className="flex items-end gap-2 rounded-xl border border-line bg-white focus-within:ring-2 focus-within:ring-accent px-3 py-2">
                    <User className="h-4 w-4 text-slate-400 mb-1.5 shrink-0" aria-hidden="true" />
                    <label htmlFor="refine-input" className="sr-only">What would you like to change?</label>
                    <textarea id="refine-input" ref={inputRef} rows={2} value={text} disabled={busy}
                      onChange={(e) => setText(e.target.value)}
                      onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submitRefine(); } }}
                      placeholder="What would you like to change? e.g. make the kitchen bigger, or swap bedroom 2 and dressing"
                      className="flex-1 resize-none bg-transparent text-xs text-ink-900 placeholder:text-slate-400 focus:outline-none py-1" />
                    <Button type="button" variant="secondary" size="sm" loading={assistBusy}
                      disabled={busy || assistBusy || !text.trim()}
                      onClick={() => runImproveAssist('refine')}
                      leftIcon={!assistBusy ? <Sparkles className="h-3.5 w-3.5 text-accent" /> : undefined}>
                      Improve with AI
                    </Button>
                    <Button type="submit" variant="primary" size="sm" loading={busy} disabled={busy || !text.trim()}
                      leftIcon={!busy ? <Send className="h-3.5 w-3.5" /> : undefined}>
                      {busy ? 'Applying…' : 'Apply'}
                    </Button>
                  </div>
                  <p className="text-[10px] text-slate-400">Enter to apply · Shift + Enter for a new line</p>
                </form>
              ) : (
                <div className="space-y-2.5">
                  {(assistData || assistError) && (
                    <PromptImproveBox
                      data={assistData}
                      error={assistError}
                      onSelect={(optText) => {
                        setVarText(optText);
                        setAssistData(null);
                        setAssistError(null);
                      }}
                      onDismiss={() => {
                        setAssistData(null);
                        setAssistError(null);
                      }}
                    />
                  )}
                  <div className="flex items-end gap-2 rounded-xl border border-line bg-white focus-within:ring-2 focus-within:ring-accent px-3 py-2">
                    <label htmlFor="variation-input" className="sr-only">What should be different</label>
                    <textarea id="variation-input" rows={2} value={varText} disabled={busy}
                      onChange={(e) => setVarText(e.target.value)}
                      placeholder="What should be different? For example: bedrooms in one wing, a courtyard, open kitchen (optional)"
                      className="flex-1 resize-none bg-transparent text-xs text-ink-900 placeholder:text-slate-400 focus:outline-none py-1" />
                    <Button type="button" variant="secondary" size="sm" loading={assistBusy}
                      disabled={busy || assistBusy || !varText.trim()}
                      onClick={() => runImproveAssist('variation')}
                      leftIcon={!assistBusy ? <Sparkles className="h-3.5 w-3.5 text-accent" /> : undefined}>
                      Improve with AI
                    </Button>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <p className="text-xs text-slate-600 max-w-md">Same plot and rooms, unless you write a change above.</p>
                    {brief ? (
                      <Button type="button" variant="primary" size="sm" loading={optsBusy} disabled={busy || optsBusy || !canVary} onClick={() => void loadLayouts(varText.trim())}
                        leftIcon={!optsBusy ? <RotateCcw className="h-3.5 w-3.5" /> : undefined}>
                        {optsBusy ? 'Planning' : opts.length ? 'Show 3 different layouts' : 'Show 3 layouts'}
                      </Button>
                    ) : (
                      <Button type="button" variant="primary" size="sm" loading={busy} disabled={busy || !canVary} onClick={runVariation}
                        leftIcon={!busy ? <RotateCcw className="h-3.5 w-3.5" /> : undefined}>
                        {busy ? 'Generating…' : 'Create new layout'}
                      </Button>
                    )}
                  </div>
                </div>
              )}
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};

interface RefineDesignDrawerProps {
  open: boolean;
  onClose: () => void;
  currentVersion: number;
  busy: boolean;
  error: string | null;
  questions: Array<{ id: string; question: string; options?: Array<{ id: string; label: string }> }> | null;
  onSubmit: (text: string) => void;
  onAnswerChoice: (questionId: string, optionId: string, label: string) => void;
  projectId?: string;
  onOpenVariation?: () => void;
  brief?: string;
}

/** Refine design: centred dialog (kept under its old name so every page that uses it gets the new dialog). */
export const RefineDesignDrawer: React.FC<RefineDesignDrawerProps> = ({ onOpenVariation, ...props }) => (
  <DesignChangeDialog {...props} initialTab="refine"
    onSwitchTab={onOpenVariation ? (t) => { if (t === 'variation') onOpenVariation(); } : undefined} />
);

interface NewVariationModalProps {
  open: boolean;
  onClose: () => void;
  busy: boolean;
  onConfirm: (note?: string, layoutOptionId?: string) => void;
  projectId?: string;
  currentVersion?: number;
  onOpenRefine?: () => void;
  brief?: string;
}

/** New variation: the same centred dialog on its "New layouts" tab, with the same history. */
export const NewVariationModal: React.FC<NewVariationModalProps> = ({ onConfirm, onOpenRefine, ...props }) => (
  <DesignChangeDialog {...props} initialTab="variation" onVariation={onConfirm}
    onSwitchTab={onOpenRefine ? (t) => { if (t === 'refine') onOpenRefine(); } : undefined} />
);
