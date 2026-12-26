import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowRight, Loader2, Pencil, RotateCcw, Undo2 } from 'lucide-react';
import { Button } from '../../design-system';
import { apiService, type InterviewReply, type InterviewTurn } from '../../services/apiService';

/**
 * The architect's interview. The server reads the whole talk after every answer, says what the answer means for the
 * house and asks the next question from it (generation/architect_interview.py). This component keeps the turns, so
 * any answer can be changed and the interview carries on from there. It survives a page reload.
 */

const KEEP = 'archicraft_interview_v4';

interface Said extends InterviewTurn {
  reflection?: string;
}

interface Props {
  busy?: boolean;
  externalMessage?: { text: string; seq: number } | null;
  onComplete: (compiledPrompt: string) => void;
}

function load(): { brief: string; turns: Said[] } | null {
  try {
    const d = JSON.parse(sessionStorage.getItem(KEEP) || 'null');
    return d && typeof d.brief === 'string' && Array.isArray(d.turns) ? d : null;
  } catch {
    return null;
  }
}

const Architect: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div className="flex max-w-[44rem] gap-3">
    <span aria-hidden="true" className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-full bg-accent text-sm font-bold text-[var(--on-accent)]">A</span>
    <div className="min-w-0 space-y-2 text-[15px] leading-relaxed text-ink-900">{children}</div>
  </div>
);

export const InterviewMethod: React.FC<Props> = ({ busy = false, externalMessage, onComplete }) => {
  const [kept] = useState(load);
  const seed = externalMessage?.text?.trim() || '';
  const [brief, setBrief] = useState(seed || kept?.brief || '');
  const [turns, setTurns] = useState<Said[]>(seed ? [] : kept?.turns || []);
  const [reply, setReply] = useState<InterviewReply | null>(null);
  const [started, setStarted] = useState(Boolean(seed) || Boolean(kept));
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [text, setText] = useState('');
  const [finalBrief, setFinalBrief] = useState('');
  const seq = useRef(0);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const ask = useCallback(async (b: string, t: Said[], finish = false) => {
    const mine = ++seq.current;
    setLoading(true);
    setError(null);
    try {
      const r = await apiService.interviewTurn({ brief: b, turns: t.map(({ id, q, a, skipped }) => ({ id, q, a, skipped })), finish });
      if (mine !== seq.current) return;
      setReply(r);
      if (r.done && r.brief) setFinalBrief(r.brief);
    } catch (e: any) {
      if (mine === seq.current) setError(e?.message || 'The interview could not continue. Please try again.');
    } finally {
      if (mine === seq.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (started) void ask(brief, turns);
    // only on arrival: later turns are asked for by the answer itself
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!started) return;
    try {
      sessionStorage.setItem(KEEP, JSON.stringify({ brief, turns }));
    } catch {
      // private mode: the interview simply does not survive a reload
    }
  }, [started, brief, turns]);

  useEffect(() => {
    if (started && turns.length) endRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'nearest' });
  }, [reply, loading, started, turns.length]);

  const q = reply?.question;

  const answer = (a: string, skipped = false) => {
    if (!q || loading || (!skipped && !a.trim())) return;
    const next = [...turns, { id: q.id, q: q.question, a: skipped ? '' : a.trim(), skipped, reflection: reply?.reflection }];
    setTurns(next);
    setText('');
    void ask(brief, next);
  };

  /** Back to an earlier question: what came after it depended on that answer, so it is asked again. */
  const reopen = (i: number) => {
    const old = turns[i];
    const next = turns.slice(0, i);
    setTurns(next);
    setText(old.skipped ? '' : old.a);
    setFinalBrief('');
    void ask(brief, next);
    window.setTimeout(() => inputRef.current?.focus(), 60);
  };

  const restart = () => {
    seq.current++;
    try {
      sessionStorage.removeItem(KEEP);
    } catch {
      // nothing kept
    }
    setTurns([]);
    setReply(null);
    setFinalBrief('');
    setText('');
    setStarted(false);
    setLoading(false);
  };

  if (!started) {
    return (
      <section className="rounded-[12px] border border-line bg-surface p-5 sm:p-7">
        <div className="max-w-[44rem] space-y-5">
          <div className="space-y-2">
            <h2 className="text-xl font-semibold text-ink-900">Talk it through with the architect</h2>
            <p className="text-[15px] leading-relaxed text-[var(--text-2)]">
              About ten questions, one at a time. Each one follows from what you just said, and you can change any answer. English or Roman Urdu.
            </p>
          </div>
          <div className="space-y-2">
            <label htmlFor="iv-start" className="block text-sm font-medium text-ink-900">Tell me what you have in mind</label>
            <textarea
              id="iv-start"
              rows={4}
              value={brief}
              onChange={(e) => setBrief(e.target.value)}
              placeholder="For example: we have a 10 marla plot in DHA Lahore. My parents will live with us and we have three children."
              className="w-full rounded-[8px] border border-[var(--field-border)] bg-[var(--bg)] p-3.5 text-base text-ink-900 placeholder:text-[var(--muted-2)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            />
            <p className="text-sm text-[var(--muted)]">You can also leave this empty and start with the first question.</p>
          </div>
          <Button
            size="lg"
            onClick={() => {
              setStarted(true);
              setTurns([]);
              void ask(brief, []);
            }}
            rightIcon={<ArrowRight className="h-4 w-4" />}
          >
            Start the interview
          </Button>
        </div>
      </section>
    );
  }

  return (
    <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_19rem]">
      <section className="rounded-[12px] border border-line bg-surface" aria-label="Interview">
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3 sm:px-6">
          <p className="text-sm text-[var(--text-2)]" aria-live="polite">
            {reply?.done ? 'Interview complete' : turns.length === 0 ? 'First question' : `${turns.length} answered, about ${Math.max(1, reply?.about_left || 1)} to go`}
          </p>
          <div className="flex gap-1">
            {turns.length > 0 && (
              <Button variant="ghost" size="sm" onClick={() => reopen(turns.length - 1)} leftIcon={<Undo2 className="h-4 w-4" />}>Back</Button>
            )}
            <Button variant="ghost" size="sm" onClick={restart} leftIcon={<RotateCcw className="h-4 w-4" />}>Start over</Button>
          </div>
        </header>

        <div className="space-y-6 px-4 py-5 sm:px-6 sm:py-6">
          {turns.map((t, i) => (
            <div key={`${t.id}-${i}`} className="space-y-3">
              <Architect>
                {t.reflection && <p>{t.reflection}</p>}
                <p className="text-[var(--text-2)]">{t.q}</p>
              </Architect>
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => reopen(i)}
                  title="Change this answer"
                  className="group inline-flex max-w-[85%] cursor-pointer items-start gap-2 rounded-[12px] rounded-br-[3px] border border-line bg-[var(--surface-2)] px-4 py-2.5 text-left text-[15px] text-ink-900 transition-colors hover:border-[var(--muted)]"
                >
                  <span className={t.skipped ? 'text-[var(--muted)]' : ''}>{t.skipped ? 'You choose for me' : t.a}</span>
                  <Pencil className="mt-1 h-3.5 w-3.5 shrink-0 text-[var(--muted)] group-hover:text-ink-900" aria-hidden="true" />
                </button>
              </div>
            </div>
          ))}

          {loading && (
            <Architect>
              <p className="flex items-center gap-2 text-[var(--text-2)]"><Loader2 className="h-4 w-4 animate-spin" /> Thinking about your answer</p>
            </Architect>
          )}

          {error && !loading && (
            <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-[8px] border border-[var(--edge-danger)] bg-[var(--tint-danger)] p-3 text-sm text-ink-900">
              <span>{error}</span>
              <Button variant="secondary" size="sm" onClick={() => void ask(brief, turns)}>Try again</Button>
            </div>
          )}

          {!loading && !error && q && (
            <div className="space-y-4">
              <Architect>
                {reply?.reflection && <p>{reply.reflection}</p>}
                <p className="text-lg font-semibold leading-snug">{q.question}</p>
                {q.why && <p className="text-sm text-[var(--muted)]">{q.why}</p>}
              </Architect>

              {q.options.length > 0 && (
                <div className={`grid gap-2 sm:pl-11 ${q.options.some((o) => o.note) ? 'sm:grid-cols-2' : 'sm:flex sm:flex-wrap'}`}>
                  {q.options.map((o) => (
                    <button
                      key={o.label}
                      type="button"
                      onClick={() => answer(o.value)}
                      className="min-h-11 cursor-pointer rounded-[8px] border border-[var(--field-border)] px-4 py-2 text-left text-[15px] text-ink-900 transition-colors hover:border-accent hover:bg-accent-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                    >
                      <span className="block font-medium">{o.label}</span>
                      {o.note && <span className="block text-sm text-[var(--muted)]">{o.note}</span>}
                    </button>
                  ))}
                </div>
              )}

              <form className="space-y-2 sm:pl-11" onSubmit={(e) => { e.preventDefault(); answer(text); }}>
                <label htmlFor="iv-answer" className="sr-only">Your answer</label>
                <div className="flex items-end gap-2">
                  <textarea
                    id="iv-answer"
                    ref={inputRef}
                    rows={1}
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && !e.shiftKey) {
                        e.preventDefault();
                        answer(text);
                      }
                    }}
                    placeholder={q.placeholder || 'Or type your answer'}
                    className="min-h-11 flex-1 resize-none rounded-[8px] border border-[var(--field-border)] bg-[var(--bg)] px-3.5 py-2.5 text-base text-ink-900 placeholder:text-[var(--muted-2)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  />
                  <Button type="submit" size="lg" disabled={!text.trim()}>Answer</Button>
                </div>
                <div className="flex flex-wrap gap-x-5 text-sm">
                  {!q.required && (
                    <button type="button" onClick={() => answer('', true)} className="min-h-10 cursor-pointer text-[var(--text-2)] underline underline-offset-4 hover:text-ink-900">You choose for me</button>
                  )}
                  {reply?.can_finish && turns.length >= 3 && (
                    <button type="button" onClick={() => void ask(brief, turns, true)} className="min-h-10 cursor-pointer text-[var(--text-2)] underline underline-offset-4 hover:text-ink-900">That is enough, write the brief</button>
                  )}
                </div>
              </form>
            </div>
          )}

          {!loading && !error && reply?.done && (
            <div className="space-y-4">
              <Architect>
                {reply.reflection && <p>{reply.reflection}</p>}
                <p className="text-lg font-semibold leading-snug">This is the brief I would work from. Correct anything that is not right.</p>
              </Architect>
              <div className="space-y-4 sm:pl-11">
                <textarea
                  rows={5}
                  aria-label="Final design brief"
                  value={finalBrief}
                  onChange={(e) => setFinalBrief(e.target.value)}
                  className="w-full rounded-[8px] border border-[var(--field-border)] bg-[var(--bg)] p-3.5 text-base leading-relaxed text-ink-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                />
                {Boolean(reply.assumed?.length) && (
                  <p className="rounded-[8px] border border-[var(--edge-warning)] bg-[var(--tint-warning)] p-3 text-sm text-ink-900">
                    You did not say, so I assumed: {reply.assumed!.join('; ')}.
                  </p>
                )}
                {Boolean(reply.notes?.length) && (
                  <div className="space-y-1 text-sm text-[var(--text-2)]">
                    <p className="font-medium text-ink-900">Also noted for whoever builds it</p>
                    <ul className="list-disc space-y-1 pl-5">{reply.notes!.map((n) => <li key={n}>{n}</li>)}</ul>
                  </div>
                )}
                <Button size="lg" loading={busy} disabled={!finalBrief.trim()} onClick={() => onComplete(finalBrief.trim())} rightIcon={<ArrowRight className="h-4 w-4" />}>
                  Continue to layouts
                </Button>
              </div>
            </div>
          )}
          <div ref={endRef} />
        </div>
      </section>

      <aside className="rounded-[12px] border border-line bg-surface p-5 lg:sticky lg:top-20" aria-label="What I know so far">
        <h3 className="text-base font-semibold text-ink-900">What I know so far</h3>
        {reply?.summary?.length ? (
          <dl className="mt-3 divide-y divide-[var(--border)] text-sm">
            {reply.summary.map((r) => (
              <div key={r.label} className="grid grid-cols-[5.5rem_1fr] gap-3 py-2.5">
                <dt className="text-[var(--muted)]">{r.label}</dt>
                <dd className="text-ink-900">{r.value}</dd>
              </div>
            ))}
          </dl>
        ) : (
          <p className="mt-2 text-sm text-[var(--muted)]">Your answers collect here.</p>
        )}
      </aside>
    </div>
  );
};
