import React, { useEffect, useState } from 'react';
import { ArrowLeft, ArrowRight, CheckCircle2, MessageSquare, RotateCcw, Sparkles, AlertCircle } from 'lucide-react';
import { Button, Card, Badge } from '../../design-system';
import { apiService } from '../../services/apiService';

interface InterviewQuestion {
  id: string;
  topic?: string;
  question: string;
  why?: string;
  required?: boolean;
  default?: string | null;
  default_label?: string | null;
  options?: Array<{ label: string; value?: string } | string>;
  free_text?: { placeholder?: string; template?: string } | null;
}

interface HistoryEntry {
  role: string;
  text: string;
  topic?: string;
}

interface AssumedDefault {
  id: string;
  label: string;
  value?: string | null;
}

interface ParsedSummary {
  plot_w?: number | null;
  plot_l?: number | null;
  area_marla?: number | null;
  floors?: number | null;
  bedrooms?: number | null;
  bathrooms?: number | null;
  style?: string | null;
  understood_as?: string;
}

interface InterviewSnapshot {
  seedPrompt: string;
  compiledPrompt: string;
  answeredIds: string[];
  structuredAnswers: Record<string, string>;
  history: HistoryEntry[];
  log: Array<{ q: string; a: string; isDefault?: boolean }>;
  questions: InterviewQuestion[];
  optionalQuestions: InterviewQuestion[];
  assumedDefaults: AssumedDefault[];
  ready: boolean;
  interviewComplete: boolean;
  understood: string;
  parsedSummary: ParsedSummary | null;
  progress: { current: number; total: number };
  validationError: string | null;
}

interface InterviewMethodProps {
  busy?: boolean;
  externalMessage?: { text: string; seq: number } | null;
  onComplete: (compiledPrompt: string) => void;
}

const DEFAULT_PROGRESS = { current: 1, total: 6 };

export const InterviewMethod: React.FC<InterviewMethodProps> = ({
  busy = false,
  externalMessage,
  onComplete,
}) => {
  const initialMsg = externalMessage?.text?.trim() || '';
  const [seedText, setSeedText] = useState(initialMsg);
  const [started, setStarted] = useState(Boolean(initialMsg));
  const [compiledPrompt, setCompiledPrompt] = useState(initialMsg);
  const [answeredIds, setAnsweredIds] = useState<string[]>([]);
  const [structuredAnswers, setStructuredAnswers] = useState<Record<string, string>>({});
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [log, setLog] = useState<Array<{ q: string; a: string; isDefault?: boolean }>>([]);
  const [questions, setQuestions] = useState<InterviewQuestion[]>([]);
  const [optionalQuestions, setOptionalQuestions] = useState<InterviewQuestion[]>([]);
  const [assumedDefaults, setAssumedDefaults] = useState<AssumedDefault[]>([]);
  const [ready, setReady] = useState(false);
  const [interviewComplete, setInterviewComplete] = useState(false);
  const [understood, setUnderstood] = useState('');
  const [parsedSummary, setParsedSummary] = useState<ParsedSummary | null>(null);
  const [progress, setProgress] = useState<{ current: number; total: number }>(DEFAULT_PROGRESS);
  const [roundNum, setRoundNum] = useState<number>(1);
  const [maxRounds, setMaxRounds] = useState<number>(3);
  const [authorityNeedsConfirm, setAuthorityNeedsConfirm] = useState<boolean>(false);
  const [notesForArchitect, setNotesForArchitect] = useState<Record<string, string>>({});
  const [editablePrompt, setEditablePrompt] = useState<string>('');
  const [validationError, setValidationError] = useState<string | null>(null);
  const [undoStack, setUndoStack] = useState<InterviewSnapshot[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [freeText, setFreeText] = useState('');

  const callInterview = async (
    baseSeedPrompt: string,
    skippedIds: string[],
    currentHistory: HistoryEntry[],
    currentAnswers: Record<string, string>,
    latestMessage?: string,
    nextRound: number = roundNum
  ) => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiService.interviewBrief({
        prompt: baseSeedPrompt,
        skipped: skippedIds,
        history: currentHistory,
        answers: currentAnswers,
        message: latestMessage,
        round_num: nextRound,
      });
      if (typeof res.compiled_brief === 'string' && res.compiled_brief.trim()) {
        setCompiledPrompt(res.compiled_brief);
      }
      if (typeof res.final_prompt === 'string' && res.final_prompt.trim()) {
        setEditablePrompt(res.final_prompt);
      } else if (typeof res.compiled_brief === 'string' && res.compiled_brief.trim()) {
        setEditablePrompt(res.compiled_brief);
      }
      if (typeof res.max_rounds === 'number' && res.max_rounds > 0) {
        setMaxRounds(res.max_rounds);
      }
      if (res.notes_for_architect && typeof res.notes_for_architect === 'object') {
        setNotesForArchitect(res.notes_for_architect);
      }
      if (Array.isArray(res.history)) {
        setHistory(res.history);
      }
      setQuestions(Array.isArray(res.questions) ? res.questions : []);
      setOptionalQuestions(Array.isArray(res.optional_questions) ? res.optional_questions : []);
      setAssumedDefaults(Array.isArray(res.assumed_defaults) ? res.assumed_defaults : []);
      setAuthorityNeedsConfirm(Boolean(res.authority_needs_confirm));
      setReady(Boolean(res.ready));
      setInterviewComplete(Boolean(res.interview_complete));
      setValidationError(res.validation_error || null);
      setParsedSummary(res.parsed || null);
      if (res.progress && typeof res.progress.total === 'number' && res.progress.total > 0) {
        const cur = Math.max(1, Number(res.progress.current) || 1);
        setProgress({ current: Math.min(res.progress.total, cur), total: res.progress.total });
      }
      setUnderstood(
        res.understood_as || (Array.isArray(res.understood) ? res.understood.join(' · ') : '')
      );
    } catch (e: any) {
      setError(e?.message || 'Could not reach the interview service. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const pushSnapshot = () => {
    setUndoStack((prev) => [
      ...prev,
      {
        seedPrompt: seedText,
        compiledPrompt,
        answeredIds,
        structuredAnswers,
        history,
        log,
        questions,
        optionalQuestions,
        assumedDefaults,
        ready,
        interviewComplete,
        understood,
        parsedSummary,
        progress,
        validationError,
      },
    ]);
  };

  const handleGoBack = () => {
    if (undoStack.length === 0 || loading) return;
    const prev = undoStack[undoStack.length - 1];
    setUndoStack((s) => s.slice(0, -1));
    setSeedText(prev.seedPrompt);
    setCompiledPrompt(prev.compiledPrompt);
    setAnsweredIds(prev.answeredIds);
    setStructuredAnswers(prev.structuredAnswers);
    setHistory(prev.history);
    setLog(prev.log);
    setQuestions(prev.questions);
    setOptionalQuestions(prev.optionalQuestions);
    setAssumedDefaults(prev.assumedDefaults);
    setReady(prev.ready);
    setInterviewComplete(prev.interviewComplete);
    setUnderstood(prev.understood);
    setParsedSummary(prev.parsedSummary);
    setProgress(prev.progress);
    setValidationError(prev.validationError);
    setError(null);
    setFreeText('');
  };

  const handleRestart = () => {
    setStarted(false);
    setCompiledPrompt('');
    setAnsweredIds([]);
    setStructuredAnswers({});
    setHistory([]);
    setLog([]);
    setQuestions([]);
    setOptionalQuestions([]);
    setAssumedDefaults([]);
    setReady(false);
    setInterviewComplete(false);
    setUnderstood('');
    setParsedSummary(null);
    setProgress(DEFAULT_PROGRESS);
    setRoundNum(1);
    setMaxRounds(3);
    setAuthorityNeedsConfirm(false);
    setNotesForArchitect({});
    setEditablePrompt('');
    setValidationError(null);
    setUndoStack([]);
    setError(null);
    setFreeText('');
  };

  const startInterview = async () => {
    const initial = seedText.trim();
    setCompiledPrompt(initial);
    setStarted(true);
    setAnsweredIds([]);
    setStructuredAnswers({});
    setHistory([]);
    setLog([]);
    setQuestions([]);
    setOptionalQuestions([]);
    setAssumedDefaults([]);
    setReady(false);
    setInterviewComplete(false);
    setUnderstood('');
    setParsedSummary(null);
    setProgress(DEFAULT_PROGRESS);
    setRoundNum(1);
    setMaxRounds(3);
    setAuthorityNeedsConfirm(false);
    setNotesForArchitect({});
    setEditablePrompt('');
    setValidationError(null);
    setUndoStack([]);
    setError(null);
    await callInterview(initial, [], [], {});
  };

  useEffect(() => {
    if (!initialMsg) return;
    const t = window.setTimeout(() => {
      void callInterview(initialMsg, [], [], {});
    }, 0);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Only show the summary when the backend explicitly marks the prompt ready and complete (or no active question while ready).
  const currentQ = interviewComplete ? undefined : questions[0];

  const submitAnswer = async (q: InterviewQuestion, answerText: string) => {
    const trimmed = answerText.trim();
    if (!trimmed) return;
    pushSnapshot();
    const fieldKey = q.topic || q.id;
    const nextAnswers = { ...structuredAnswers, [fieldKey]: trimmed };
    const nextLog = [...log, { q: q.question, a: trimmed }];
    setStructuredAnswers(nextAnswers);
    setLog(nextLog);
    setFreeText('');
    await callInterview(seedText.trim(), answeredIds, history, nextAnswers, trimmed);
  };

  const skipQuestion = async (q: InterviewQuestion) => {
    pushSnapshot();
    const skipId = q.topic || q.id;
    const nextIds = answeredIds.includes(skipId) ? answeredIds : [...answeredIds, skipId];
    const defaultLabel = q.default_label || 'Usual choice (default)';
    const nextLog = [...log, { q: q.question, a: defaultLabel, isDefault: true }];
    setAnsweredIds(nextIds);
    setLog(nextLog);
    setFreeText('');
    await callInterview(seedText.trim(), nextIds, history, structuredAnswers, 'Skip - use the usual choice.');
  };

  const answerOptional = async (q: InterviewQuestion, value: string, isDefault = false) => {
    pushSnapshot();
    const nextAnswers = isDefault ? structuredAnswers : { ...structuredAnswers, [q.id]: value };
    const nextIds = answeredIds.includes(q.id) ? answeredIds : [...answeredIds, q.id];
    const nextLog = [...log, { q: q.question, a: isDefault ? (q.default_label || 'Usual choice') : value, isDefault }];
    setStructuredAnswers(nextAnswers);
    setAnsweredIds(nextIds);
    setLog(nextLog);
    await callInterview(seedText.trim(), nextIds, history, nextAnswers, isDefault ? undefined : value);
  };

  if (!started) {
    return (
      <Card padding="lg" className="space-y-4 bg-[var(--surface)] border border-[var(--border)]">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1">
            <h3 className="text-sm font-bold text-[#ECE7DD] flex items-center gap-2">
              <MessageSquare className="h-4 w-4 text-[#C6F35E]" />
              AI Civil Architect Interview
            </h3>
            <p className="text-xs text-[#7A8B91]">
              Start with any rough idea (or leave blank). Our architect assistant asks one question at a time. Progress stays in memory for this visit.
            </p>
          </div>
          <Badge tone="neutral">In-Memory Session</Badge>
        </div>
        <textarea
          rows={4}
          value={seedText}
          onChange={(e) => setSeedText(e.target.value)}
          placeholder="e.g. 5 marla house 25x45, 2 storey, for my parents and two kids..."
          className="w-full rounded-[6px] border border-[var(--border)] bg-[#0E1113] p-3 text-sm text-[#ECE7DD] placeholder:text-[#7A8B91] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C6F35E]"
        />
        <div className="flex justify-end">
          <Button variant="primary" loading={loading} onClick={startInterview} leftIcon={<Sparkles className="h-4 w-4" />}>
            {seedText.trim() ? 'Start Interview' : 'Start Without Description'}
          </Button>
        </div>
      </Card>
    );
  }

  const pct = currentQ
    ? Math.min(100, Math.round((Math.max(1, progress.current) / Math.max(1, progress.total)) * 100))
    : ready
      ? 100
      : 0;

  return (
    <div className="grid lg:grid-cols-12 gap-4">
      <Card padding="lg" className="lg:col-span-8 space-y-5 bg-[var(--surface)] border border-[var(--border)]">
        <div className="space-y-2 border-b border-[var(--border)] pb-3">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <div className="flex items-center gap-2">
              <Badge tone="accent">
                {currentQ
                  ? `Question ${Math.max(1, progress.current)} of ${Math.max(1, progress.total)}`
                  : ready
                    ? 'Complete'
                    : `Question 1 of ${Math.max(1, progress.total)}`}
              </Badge>
              {loading && <span className="text-[11px] text-[#7A8B91] animate-pulse">Architect is thinking...</span>}
              {ready && (
                <Badge tone="success">
                  <CheckCircle2 className="h-3 w-3" /> Ready for Prompt Review
                </Badge>
              )}
            </div>
            <div className="flex items-center gap-1.5">
              {undoStack.length > 0 && (
                <Button
                  variant="ghost"
                  size="sm"
                  disabled={loading}
                  onClick={handleGoBack}
                  leftIcon={<ArrowLeft className="h-3.5 w-3.5" />}
                >
                  Go back
                </Button>
              )}
              <Button
                variant="ghost"
                size="sm"
                onClick={handleRestart}
                leftIcon={<RotateCcw className="h-3.5 w-3.5" />}
              >
                Restart
              </Button>
            </div>
          </div>
          <div className="h-1.5 w-full rounded-full bg-[#0E1113] overflow-hidden">
            <div
              className="h-full bg-[#C6F35E] transition-all duration-300"
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>

        {error && (
          <div role="alert" className="p-3 rounded-[6px] bg-red-500/10 border border-red-500/30 text-xs text-red-300 flex items-center justify-between gap-2">
            <span>{error}</span>
            <Button variant="secondary" size="sm" onClick={() => callInterview(seedText.trim(), answeredIds, history, structuredAnswers)}>
              Retry
            </Button>
          </div>
        )}

        {validationError && (
          <div role="alert" className="p-3 rounded-[6px] bg-amber-500/10 border border-amber-500/30 text-xs text-amber-200 flex items-start gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-amber-300" />
            <span>{validationError}</span>
          </div>
        )}

        {currentQ ? (
          <div className="space-y-4 animate-fade-rise">
            <div className="p-4 rounded-[10px] bg-[#0E1113] border border-[var(--border)] space-y-1.5">
              <p className="text-sm font-bold text-[#ECE7DD]">{currentQ.question}</p>
              {currentQ.why && (
                <p className="text-xs text-[#7A8B91]">
                  <span className="font-semibold text-[#C6F35E]">Why we ask:</span> {currentQ.why}
                </p>
              )}
            </div>

            {Array.isArray(currentQ.options) && currentQ.options.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {currentQ.options.map((opt, idx) => {
                  const label = typeof opt === 'string' ? opt : opt.label;
                  const val = typeof opt === 'string' ? opt : opt.value || opt.label;
                  return (
                    <button
                      key={idx}
                      type="button"
                      disabled={loading}
                      onClick={() => submitAnswer(currentQ, val)}
                      className="px-3 py-2 rounded-[6px] border border-[var(--border)] bg-[#0E1113] hover:border-[#C6F35E] hover:text-[#C6F35E] text-xs font-medium text-[#ECE7DD] transition-colors cursor-pointer"
                    >
                      {label}
                    </button>
                  );
                })}
              </div>
            )}

            <form
              onSubmit={(e) => {
                e.preventDefault();
                submitAnswer(currentQ, freeText);
              }}
              className="flex gap-2"
            >
              <input
                type="text"
                value={freeText}
                onChange={(e) => setFreeText(e.target.value)}
                placeholder={currentQ.free_text?.placeholder || 'Type your answer...'}
                className="flex-1 rounded-[6px] border border-[var(--border)] bg-[#0E1113] px-3 py-2 text-xs text-[#ECE7DD] placeholder:text-[#7A8B91] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C6F35E]"
              />
              <Button type="submit" variant="primary" size="sm" loading={loading} disabled={!freeText.trim()}>
                Answer
              </Button>
            </form>

            {!currentQ.required && (
              <div className="flex items-center justify-between gap-2">
                <button
                  type="button"
                  disabled={loading}
                  onClick={() => skipQuestion(currentQ)}
                  className="text-xs text-[#7A8B91] hover:text-[#ECE7DD] underline cursor-pointer"
                >
                  Skip - use the usual choice
                </button>
                {ready && (
                  <button
                    type="button"
                    disabled={loading}
                    onClick={() => {
                      setInterviewComplete(true);
                      setEditablePrompt((p) => p || compiledPrompt);
                    }}
                    className="text-xs text-[#C6F35E] hover:underline cursor-pointer"
                  >
                    Finish now
                  </button>
                )}
              </div>
            )}
          </div>
        ) : ready ? (
          <div className="space-y-4">
            <div className="p-4 rounded-[10px] border border-[#C6F35E]/30 bg-[#0E1113] space-y-3">
              <div className="flex items-center justify-between gap-2">
                <p className="text-sm font-bold text-[#ECE7DD]">Design Prompt Summary</p>
                <Badge tone="success">Ready</Badge>
              </div>
              {parsedSummary && (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                  <div className="p-2.5 rounded-[6px] bg-[var(--surface)] border border-[var(--border)]">
                    <p className="text-[10px] text-[#7A8B91]">Plot</p>
                    <p className="font-semibold text-[#ECE7DD]">
                      {parsedSummary.plot_w && parsedSummary.plot_l
                        ? `${parsedSummary.plot_w} × ${parsedSummary.plot_l} ft`
                        : 'Auto'}
                    </p>
                  </div>
                  <div className="p-2.5 rounded-[6px] bg-[var(--surface)] border border-[var(--border)]">
                    <p className="text-[10px] text-[#7A8B91]">Storeys</p>
                    <p className="font-semibold text-[#ECE7DD]">{parsedSummary.floors ?? 'Architect decides'}</p>
                  </div>
                  <div className="p-2.5 rounded-[6px] bg-[var(--surface)] border border-[var(--border)]">
                    <p className="text-[10px] text-[#7A8B91]">Bedrooms</p>
                    <p className="font-semibold text-[#ECE7DD]">{parsedSummary.bedrooms || 'Auto'}</p>
                  </div>
                  <div className="p-2.5 rounded-[6px] bg-[var(--surface)] border border-[var(--border)]">
                    <p className="text-[10px] text-[#7A8B91]">Style</p>
                    <p className="font-semibold text-[#ECE7DD]">{parsedSummary.style || 'Modern'}</p>
                  </div>
                </div>
              )}

              <textarea
                rows={4}
                value={editablePrompt || compiledPrompt}
                onChange={(e) => setEditablePrompt(e.target.value)}
                aria-label="Final design prompt"
                className="w-full p-3 rounded-[6px] bg-[var(--surface)] border border-[var(--border)] text-xs font-mono text-[#ECE7DD] leading-relaxed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C6F35E]"
              />

              {Object.keys(notesForArchitect).length > 0 && (
                <div className="p-2.5 rounded-[6px] bg-[var(--surface)] border border-[var(--border)] text-[11px] text-[#7A8B91] space-y-1">
                  <p className="font-semibold text-[#ECE7DD]">Notes for the architect (not used by the generator):</p>
                  <ul className="list-disc list-inside space-y-0.5">
                    {Object.entries(notesForArchitect).map(([k, v]) => (
                      <li key={k}>{k.replace(/_/g, ' ')}: {v}</li>
                    ))}
                  </ul>
                </div>
              )}

              {authorityNeedsConfirm && (
                <div className="p-2.5 rounded-[6px] bg-amber-500/15 border border-amber-500/40 text-[11px] text-amber-200">
                  <strong>Authority not set:</strong> please confirm your city or society (e.g. LDA, CDA, DHA, RDA, Bahria Town) before generating.
                </div>
              )}

              {assumedDefaults.length > 0 && (
                <div className="p-2.5 rounded-[6px] bg-amber-500/10 border border-amber-500/30 text-[11px] text-amber-200 space-y-1">
                  <p className="font-semibold">Usual choices assumed:</p>
                  <ul className="list-disc list-inside space-y-0.5">
                    {assumedDefaults.map((d) => (
                      <li key={d.id}>{d.label}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>

            {optionalQuestions.length > 0 && (
              <div className="space-y-2.5 pt-2 border-t border-[var(--border)]">
                <div className="flex items-center justify-between">
                  <p className="text-xs font-bold text-[#ECE7DD]">
                    Optional details (Round {roundNum} of {maxRounds} — skip anything you don&apos;t need)
                  </p>
                  {roundNum < maxRounds && (
                    <button
                      type="button"
                      disabled={loading}
                      onClick={() => {
                        const next = roundNum + 1;
                        setRoundNum(next);
                        void callInterview(seedText.trim(), answeredIds, history, structuredAnswers, undefined, next);
                      }}
                      className="text-[11px] text-[#C6F35E] hover:underline cursor-pointer"
                    >
                      More optional details →
                    </button>
                  )}
                </div>
                <div className="space-y-2">
                  {optionalQuestions.slice(0, 5).map((oq) => (
                    <div key={oq.id} className="p-3 rounded-[8px] bg-[#0E1113] border border-[var(--border)] space-y-2">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="text-xs font-semibold text-[#ECE7DD]">{oq.question}</p>
                          {oq.why && <p className="text-[11px] text-[#7A8B91]">{oq.why}</p>}
                        </div>
                        <button
                          type="button"
                          disabled={loading}
                          onClick={() => answerOptional(oq, oq.default || '', true)}
                          className="text-[11px] text-[#7A8B91] hover:text-[#ECE7DD] underline shrink-0 cursor-pointer"
                        >
                          Skip
                        </button>
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {(oq.options || []).map((opt, idx) => {
                          const label = typeof opt === 'string' ? opt : opt.label;
                          const val = typeof opt === 'string' ? opt : opt.value || opt.label;
                          return (
                            <button
                              key={idx}
                              type="button"
                              disabled={loading}
                              onClick={() => answerOptional(oq, val, false)}
                              className="px-2.5 py-1 rounded-[5px] border border-[var(--border)] bg-[var(--surface)] hover:border-[#C6F35E] hover:text-[#C6F35E] text-[11px] text-[#ECE7DD] transition-colors cursor-pointer"
                            >
                              {label}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="flex items-center justify-between gap-2">
              {undoStack.length > 0 && (
                <Button variant="secondary" size="sm" onClick={handleGoBack} leftIcon={<ArrowLeft className="h-3.5 w-3.5" />}>
                  Go back &amp; edit
                </Button>
              )}
              <Button
                variant="accent"
                loading={busy}
                disabled={!ready}
                onClick={() => onComplete((editablePrompt || compiledPrompt).trim())}
                rightIcon={<ArrowRight className="h-4 w-4" />}
              >
                Prepare Design Prompt
              </Button>
            </div>
          </div>
        ) : (
          <div className="p-4 rounded-[8px] border border-[var(--border)] bg-[#0E1113] text-xs text-[#7A8B91]">
            Still gathering your plot size. Click Retry or Restart to continue.
          </div>
        )}

        {currentQ && ready && (
          <div className="pt-3 border-t border-[var(--border)] flex justify-end">
            <Button
              variant="accent"
              size="sm"
              loading={busy}
              onClick={() => onComplete(compiledPrompt)}
              rightIcon={<ArrowRight className="h-4 w-4" />}
            >
              Proceed to Prompt Review
            </Button>
          </div>
        )}
      </Card>

      {/* Session Memory Side Panel */}
      <Card padding="md" className="lg:col-span-4 space-y-3 bg-[var(--surface)] border border-[var(--border)]">
        <p className="text-xs font-bold text-[#ECE7DD] uppercase tracking-wider">Session Memory</p>
        {understood && <p className="text-xs text-[#C6F35E] font-medium">{understood}</p>}
        <div className="space-y-2 max-h-64 overflow-y-auto">
          {log.length === 0 ? (
            <p className="text-xs text-[#7A8B91]">Answers will appear here as you reply.</p>
          ) : (
            log.map((entry, idx) => (
              <div key={idx} className="p-2.5 rounded-[6px] bg-[#0E1113] border border-[var(--border)] text-[11px] space-y-0.5">
                <p className="text-[#7A8B91]">{entry.q}</p>
                <p className={entry.isDefault ? 'font-medium text-amber-200' : 'font-semibold text-[#ECE7DD]'}>
                  {entry.a}
                </p>
              </div>
            ))
          )}
        </div>
      </Card>
    </div>
  );
};
