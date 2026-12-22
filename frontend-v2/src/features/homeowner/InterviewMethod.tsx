import React, { useEffect, useState } from 'react';
import { ArrowLeft, ArrowRight, CheckCircle2, MessageSquare, RotateCcw, Sparkles } from 'lucide-react';
import { Button, Card, Badge } from '../../design-system';
import { apiService } from '../../services/apiService';

interface InterviewQuestion {
  id: string;
  question: string;
  why?: string;
  required?: boolean;
  options?: Array<{ label: string; value?: string } | string>;
  free_text?: { placeholder?: string; template?: string } | null;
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
  brief: string;
  answeredIds: string[];
  log: Array<{ q: string; a: string }>;
  questions: InterviewQuestion[];
  ready: boolean;
  understood: string;
  parsedSummary: ParsedSummary | null;
}

interface InterviewMethodProps {
  busy?: boolean;
  externalMessage?: { text: string; seq: number } | null;
  onComplete: (compiledBrief: string) => void;
}

export const InterviewMethod: React.FC<InterviewMethodProps> = ({
  busy = false,
  externalMessage,
  onComplete,
}) => {
  const initialMsg = externalMessage?.text?.trim() || '';
  const [seedText, setSeedText] = useState(initialMsg);
  const [started, setStarted] = useState(Boolean(initialMsg));
  const [brief, setBrief] = useState(initialMsg);
  const [answeredIds, setAnsweredIds] = useState<string[]>([]);
  const [log, setLog] = useState<Array<{ q: string; a: string }>>([]);
  const [questions, setQuestions] = useState<InterviewQuestion[]>([]);
  const [ready, setReady] = useState(false);
  const [understood, setUnderstood] = useState('');
  const [parsedSummary, setParsedSummary] = useState<ParsedSummary | null>(null);
  const [progress, setProgress] = useState<{ current: number; total: number }>({ current: 1, total: 6 });
  const [undoStack, setUndoStack] = useState<InterviewSnapshot[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [freeText, setFreeText] = useState('');

  const callInterview = async (
    currentBrief: string,
    skippedIds: string[],
    currentLog: Array<{ q: string; a: string }>,
    latestMessage?: string
  ) => {
    setLoading(true);
    setError(null);
    try {
      const history: Array<{ role: string; text: string }> = [];
      for (const item of currentLog) {
        if (item.q) history.push({ role: 'architect', text: item.q });
        if (item.a) history.push({ role: 'user', text: item.a });
      }
      const res = await apiService.interviewBrief({
        prompt: currentBrief,
        skipped: skippedIds,
        history,
        message: latestMessage,
      });
      if (res.compiled_brief) setBrief(res.compiled_brief);
      setQuestions(res.questions || []);
      setReady(Boolean(res.ready));
      setParsedSummary(res.parsed || null);
      if (res.progress && typeof res.progress.total === 'number') {
        setProgress(res.progress);
      }
      setUnderstood(
        res.understood_as || (Array.isArray(res.understood) ? res.understood.join(' · ') : '')
      );
    } catch (e: any) {
      setError(e?.message || 'Could not reach /api/brief/interview.');
    } finally {
      setLoading(false);
    }
  };

  const pushSnapshot = () => {
    setUndoStack((prev) => [
      ...prev,
      {
        brief,
        answeredIds,
        log,
        questions,
        ready,
        understood,
        parsedSummary,
      },
    ]);
  };

  const handleGoBack = () => {
    if (undoStack.length === 0 || loading) return;
    const prev = undoStack[undoStack.length - 1];
    setUndoStack((s) => s.slice(0, -1));
    setBrief(prev.brief);
    setAnsweredIds(prev.answeredIds);
    setLog(prev.log);
    setQuestions(prev.questions);
    setReady(prev.ready);
    setUnderstood(prev.understood);
    setParsedSummary(prev.parsedSummary);
    setError(null);
    setFreeText('');
  };

  const startInterview = async () => {
    const initial = seedText.trim();
    setBrief(initial);
    setStarted(true);
    setAnsweredIds([]);
    setLog([]);
    setQuestions([]);
    setUndoStack([]);
    setParsedSummary(null);
    await callInterview(initial, [], []);
  };

  useEffect(() => {
    if (!initialMsg) return;
    const t = window.setTimeout(() => {
      void callInterview(initialMsg, [], [], initialMsg);
    }, 0);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const remaining = questions.filter((q) => !answeredIds.includes(q.id));
  const currentQ = remaining[0];

  const submitAnswer = async (q: InterviewQuestion, answerText: string) => {
    const trimmed = answerText.trim();
    if (!trimmed) return;
    pushSnapshot();
    const template = q.free_text?.template || '{answer}';
    let sentence = template.replace('{answer}', trimmed);
    if (!/[.!?]$/.test(sentence)) sentence += '.';
    const nextBrief = `${brief}${brief ? ' ' : ''}${sentence}`.trim();
    const nextIds = [...answeredIds, q.id];
    const nextLog = [...log, { q: q.question, a: trimmed }];
    setBrief(nextBrief);
    setAnsweredIds(nextIds);
    setLog(nextLog);
    setFreeText('');
    await callInterview(nextBrief, nextIds, nextLog, trimmed);
  };

  const skipQuestion = async (q: InterviewQuestion) => {
    pushSnapshot();
    const nextIds = [...answeredIds, q.id];
    const nextLog = [...log, { q: q.question, a: "Architect's discretion (skipped)" }];
    setAnsweredIds(nextIds);
    setLog(nextLog);
    setFreeText('');
    await callInterview(brief, nextIds, nextLog, 'Let the architect decide this part.');
  };

  if (!started) {
    return (
      <Card padding="lg" className="space-y-4">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1">
            <h3 className="text-sm font-bold text-ink-900 flex items-center gap-2">
              <MessageSquare className="h-4 w-4 text-accent" />
              AI Civil Architect Interview
            </h3>
            <p className="text-xs text-slate-500">
              Start with any rough idea (or leave blank). Our architect assistant asks one question at a time. Session progress is kept in memory for this visit.
            </p>
          </div>
          <Badge tone="neutral">In-Memory Session</Badge>
        </div>
        <textarea
          rows={4}
          value={seedText}
          onChange={(e) => setSeedText(e.target.value)}
          placeholder="e.g. 5 marla house 25x45, 2 storey, for my parents and two kids..."
          className="w-full rounded-[6px] border border-line bg-surface p-3 text-sm text-ink-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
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
    : 100;

  return (
    <div className="grid lg:grid-cols-12 gap-4">
      <Card padding="lg" className="lg:col-span-8 space-y-5">
        <div className="space-y-2 border-b border-line pb-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Badge tone="accent">
                {currentQ ? `Question ${progress.current} of ${progress.total}` : 'Complete'}
              </Badge>
              {loading && <span className="text-[11px] text-slate-500 animate-pulse">Architect is thinking...</span>}
              {ready && (
                <Badge tone="success">
                  <CheckCircle2 className="h-3 w-3" /> Ready for Brief Review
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
                onClick={() => {
                  setStarted(false);
                  setLog([]);
                  setAnsweredIds([]);
                  setQuestions([]);
                  setUndoStack([]);
                }}
                leftIcon={<RotateCcw className="h-3.5 w-3.5" />}
              >
                Restart
              </Button>
            </div>
          </div>
          <div className="h-1.5 w-full rounded-full bg-paper overflow-hidden">
            <div
              className="h-full bg-accent transition-all duration-300"
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>

        {error && (
          <div role="alert" className="p-3 rounded-[6px] bg-red-50 border border-red-200 text-xs text-danger flex items-center justify-between gap-2">
            <span>{error}</span>
            <Button variant="secondary" size="sm" onClick={() => callInterview(brief, answeredIds, log)}>
              Retry
            </Button>
          </div>
        )}

        {currentQ ? (
          <div className="space-y-4 animate-fade-rise">
            <div className="p-3.5 rounded-[10px] bg-[#FAF8F5] border border-[var(--border)] space-y-1">
              <p className="text-sm font-bold text-ink-900">{currentQ.question}</p>
              {currentQ.why && <p className="text-xs text-slate-500">{currentQ.why}</p>}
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
                      className="px-3 py-2 rounded-[6px] border border-line bg-paper hover:border-accent hover:bg-accent-soft/50 text-xs font-medium text-ink-900 cursor-pointer"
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
                className="flex-1 rounded-[6px] border border-line bg-surface px-3 py-2 text-xs text-ink-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              />
              <Button type="submit" variant="primary" size="sm" loading={loading} disabled={!freeText.trim()}>
                Answer
              </Button>
            </form>

            {!currentQ.required && (
              <button
                type="button"
                disabled={loading}
                onClick={() => skipQuestion(currentQ)}
                className="text-xs text-slate-500 hover:text-ink-900 underline cursor-pointer"
              >
                Let architect decide (skip)
              </button>
            )}
          </div>
        ) : (
          <div className="space-y-4">
            <div className="p-4 rounded-[10px] border border-accent/30 bg-teal-50/40 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <p className="text-sm font-bold text-ink-900">Design Brief Summary</p>
                <Badge tone="success">Ready</Badge>
              </div>
              {parsedSummary && (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                  <div className="p-2 rounded bg-white border border-line">
                    <p className="text-[10px] text-slate-500">Plot</p>
                    <p className="font-semibold text-ink-900">
                      {parsedSummary.plot_w && parsedSummary.plot_l
                        ? `${parsedSummary.plot_w} × ${parsedSummary.plot_l} ft`
                        : 'Auto'}
                    </p>
                  </div>
                  <div className="p-2 rounded bg-white border border-line">
                    <p className="text-[10px] text-slate-500">Storeys</p>
                    <p className="font-semibold text-ink-900">{parsedSummary.floors ?? 'Architect decides'}</p>
                  </div>
                  <div className="p-2 rounded bg-white border border-line">
                    <p className="text-[10px] text-slate-500">Bedrooms</p>
                    <p className="font-semibold text-ink-900">{parsedSummary.bedrooms || 'Auto'}</p>
                  </div>
                  <div className="p-2 rounded bg-white border border-line">
                    <p className="text-[10px] text-slate-500">Style</p>
                    <p className="font-semibold text-ink-900">{parsedSummary.style || 'Modern'}</p>
                  </div>
                </div>
              )}
              <div className="p-3 rounded-[6px] bg-white border border-line text-xs font-mono text-ink-900 leading-relaxed">
                {brief || 'No brief details yet.'}
              </div>
            </div>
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
                onClick={() => onComplete(brief)}
                rightIcon={<ArrowRight className="h-4 w-4" />}
              >
                Prepare Design Brief
              </Button>
            </div>
          </div>
        )}

        {currentQ && ready && (
          <div className="pt-3 border-t border-line flex justify-end">
            <Button
              variant="accent"
              size="sm"
              loading={busy}
              onClick={() => onComplete(brief)}
              rightIcon={<ArrowRight className="h-4 w-4" />}
            >
              Proceed to Design Brief Review
            </Button>
          </div>
        )}
      </Card>

      {/* Session Memory Side Panel */}
      <Card padding="md" className="lg:col-span-4 space-y-3">
        <p className="text-xs font-bold text-ink-900 uppercase tracking-wider">Session Memory</p>
        {understood && <p className="text-xs text-accent font-medium">{understood}</p>}
        <div className="space-y-2 max-h-64 overflow-y-auto">
          {log.length === 0 ? (
            <p className="text-xs text-slate-500">Answers will appear here as you reply.</p>
          ) : (
            log.map((entry, idx) => (
              <div key={idx} className="p-2 rounded-[6px] bg-paper border border-line text-[11px] space-y-0.5">
                <p className="text-slate-500">{entry.q}</p>
                <p className="font-semibold text-ink-900">{entry.a}</p>
              </div>
            ))
          )}
        </div>
      </Card>
    </div>
  );
};
