import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowRight, Check, Loader2, Pencil, RotateCcw, Undo2 } from 'lucide-react';
import { Button } from '../../design-system';
import { PlotPreview } from './PlotPreview';
import type { BriefReading } from './BriefReviewGate';
import { apiService, type InterviewReply, type InterviewTurn } from '../../services/apiService';

/**
 * The architect's interview. The server reads the whole talk after every answer, says what the answer means for the
 * house and asks the next question from it (generation/architect_interview.py). This component keeps the turns, so
 * any answer can be changed and the interview carries on from there. It survives a page reload.
 */

const KEEP = 'archicraft_interview_v5';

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

/** The five parts of the talk, with the one we are in. */
const Stages: React.FC<{ stages: NonNullable<InterviewReply['stages']> }> = ({ stages }) => {
  const now = Math.max(0, stages.findIndex((s) => s.state === 'now'));
  const all = stages.every((s) => s.state === 'done');
  return (
    <>
      <ol className="hidden gap-2 md:flex" aria-label="Parts of the interview">
        {stages.map((s) => (
          <li key={s.id} aria-current={s.state === 'now' ? 'step' : undefined} className="min-w-0 flex-1">
            <span className={`block h-1 rounded-full transition-colors duration-500 ${s.state === 'done' ? 'bg-accent' : s.state === 'now' ? 'bg-accent/50' : 'bg-[var(--border)]'}`} />
            <span className={`mt-2 flex items-center gap-1.5 text-sm ${s.state === 'now' ? 'font-semibold text-ink-900' : s.state === 'done' ? 'text-[var(--text-2)]' : 'text-[var(--muted)]'}`}>
              {s.state === 'done' && <Check className="h-3.5 w-3.5 text-accent" aria-hidden="true" />}
              {s.label}
            </span>
          </li>
        ))}
      </ol>
      <div className="md:hidden" aria-hidden="true">
        <div className="flex gap-1.5">
          {stages.map((s) => <span key={s.id} className={`h-1 flex-1 rounded-full ${s.state === 'done' ? 'bg-accent' : s.state === 'now' ? 'bg-accent/50' : 'bg-[var(--border)]'}`} />)}
        </div>
        <p className="mt-2 text-sm font-medium text-ink-900">{all ? 'All parts covered' : stages[now].label}</p>
      </div>
    </>
  );
};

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
  const topRef = useRef<HTMLDivElement>(null);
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
    // the new question is always at the top of the card: bring it back into view after a tap further down
    const top = topRef.current?.getBoundingClientRect?.().top ?? 0;
    if (started && turns.length && top < 0) topRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'start' });
  }, [reply, loading, started, turns.length]);

  const q = reply?.question;
  const waitText = turns.length > 4 && (reply?.about_left ?? 9) <= 1 ? 'Trying the plan on your plot before I write it down. This can take 20 seconds.' : 'Thinking about your answer';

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

  const sheet = reply?.plot
    ? ({ plot: { width_ft: reply.plot.w, length_ft: reply.plot.l }, feasibility: reply.plot.box ? { envelope: reply.plot.box } : undefined } as unknown as BriefReading)
    : null;

  if (!started) {
    return (
      <section className="grid overflow-hidden rounded-[14px] border border-line bg-surface lg:grid-cols-[minmax(0,1fr)_21rem]">
        <div className="space-y-6 p-5 sm:p-8">
          <div className="max-w-[40rem] space-y-2">
            <h2 className="text-2xl font-semibold text-ink-900">Sit down with the architect</h2>
            <p className="text-base leading-relaxed text-[var(--text-2)]">
              Tell me about your plot and your family. I ask one thing at a time, and each question comes from what you just told me.
              English or Roman Urdu, as you like.
            </p>
          </div>
          <div className="space-y-2">
            <label htmlFor="iv-start" className="block text-base font-medium text-ink-900">What do you have in mind?</label>
            <textarea
              id="iv-start"
              rows={5}
              value={brief}
              onChange={(e) => setBrief(e.target.value)}
              placeholder="For example: we have a 10 marla plot in DHA Lahore. My parents will live with us and we have three children."
              className="w-full rounded-[10px] border border-[var(--field-border)] bg-[var(--bg)] p-4 text-base leading-relaxed text-ink-900 placeholder:text-[var(--muted-2)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            />
            <p className="text-sm text-[var(--muted)]">Leave it empty if you prefer to start with the first question.</p>
          </div>
          <Button
            size="lg"
            className="w-full sm:w-auto"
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
        <aside className="border-t border-line bg-[var(--surface-2)] p-5 sm:p-8 lg:border-l lg:border-t-0" aria-label="What we will cover">
          <h3 className="text-base font-semibold text-ink-900">What we will settle</h3>
          <dl className="mt-4 space-y-4 text-[15px]">
            {[
              ['Plot and rules', 'Size, real shape, society, and how much you leave open'],
              ['Family', 'Who lives there, parents, guests, a second family or tenants'],
              ['Rooms', 'Floors, bedrooms, kitchen, stairs, and what to protect if space is short'],
              ['Parking and garden', 'Cars, motorbikes, lawns, a courtyard'],
              ['Look and budget', 'The style of the front and what you want to spend'],
            ].map(([a, b]) => (
              <div key={a}>
                <dt className="font-medium text-ink-900">{a}</dt>
                <dd className="text-[var(--text-2)]">{b}</dd>
              </div>
            ))}
          </dl>
        </aside>
      </section>
    );
  }

  return (
    <div className="space-y-5" ref={topRef} style={{ scrollMarginTop: '5rem' }}>
      {reply?.stages && <Stages stages={reply.stages} />}
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_21rem]">
        <section className="overflow-hidden rounded-[14px] border border-line bg-surface" aria-label="Interview">
          <header className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-2.5 sm:px-7">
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

          <div className="px-4 py-6 sm:px-7 sm:py-8">
            {loading && (
              <p className="flex min-h-48 items-center gap-2.5 text-base text-[var(--text-2)]"><Loader2 className="h-5 w-5 animate-spin text-accent" /> {waitText}</p>
            )}

            {error && !loading && (
              <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-[8px] border border-[var(--edge-danger)] bg-[var(--tint-danger)] p-3 text-sm text-ink-900">
                <span>{error}</span>
                <Button variant="secondary" size="sm" onClick={() => void ask(brief, turns)}>Try again</Button>
              </div>
            )}

            {!loading && !error && q && (
              <div className="space-y-6">
                <div className="max-w-[44rem] space-y-3">
                  {reply?.reflection && <p className="text-base leading-relaxed text-[var(--text-2)]">{reply.reflection}</p>}
                  <h2 className="text-xl font-semibold leading-snug text-ink-900 sm:text-2xl">{q.question}</h2>
                  {q.why && <p className="text-[15px] text-[var(--muted)]">{q.why}</p>}
                </div>

                {q.options.length > 0 && (
                  <div className="grid gap-2.5 sm:grid-cols-2">
                    {q.options.map((o) => (
                      <button
                        key={o.label}
                        type="button"
                        onClick={() => answer(o.value)}
                        className="group flex min-h-14 cursor-pointer items-center justify-between gap-3 rounded-[10px] border border-[var(--field-border)] px-4 py-3 text-left text-base text-ink-900 transition-colors hover:border-accent hover:bg-accent-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                      >
                        <span>
                          <span className="block font-medium">{o.label}</span>
                          {o.note && <span className="block text-sm text-[var(--muted)]">{o.note}</span>}
                        </span>
                        <ArrowRight className="h-4 w-4 shrink-0 text-[var(--muted)] transition-transform group-hover:translate-x-0.5 group-hover:text-accent" aria-hidden="true" />
                      </button>
                    ))}
                  </div>
                )}

                <form className="space-y-2" onSubmit={(e) => { e.preventDefault(); answer(text); }}>
                  <label htmlFor="iv-answer" className="block text-sm font-medium text-ink-900">{q.options.length ? 'Or in your own words' : 'Your answer'}</label>
                  <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
                    <textarea
                      id="iv-answer"
                      ref={inputRef}
                      rows={2}
                      value={text}
                      onChange={(e) => setText(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' && !e.shiftKey) {
                          e.preventDefault();
                          answer(text);
                        }
                      }}
                      placeholder={q.placeholder || 'Type your answer'}
                      className="w-full flex-1 resize-none rounded-[10px] border border-[var(--field-border)] bg-[var(--bg)] px-4 py-3 text-base text-ink-900 placeholder:text-[var(--muted-2)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                    />
                    <Button type="submit" size="lg" className="w-full sm:w-auto" disabled={!text.trim()}>Answer</Button>
                  </div>
                  <div className="flex flex-wrap gap-x-5 text-[15px]">
                    {!q.required && (
                      <button type="button" onClick={() => answer('', true)} className="min-h-11 cursor-pointer text-[var(--text-2)] underline underline-offset-4 hover:text-ink-900">You choose for me</button>
                    )}
                    {reply?.can_finish && turns.length >= 3 && (
                      <button type="button" onClick={() => void ask(brief, turns, true)} className="min-h-11 cursor-pointer text-[var(--text-2)] underline underline-offset-4 hover:text-ink-900">That is enough, write the brief</button>
                    )}
                  </div>
                </form>
              </div>
            )}

            {!loading && !error && reply?.done && (
              <div className="space-y-5">
                <div className="space-y-2">
                  {reply.reflection && <p className="text-base text-[var(--text-2)]">{reply.reflection}</p>}
                  <h2 className="text-xl font-semibold leading-snug text-ink-900 sm:text-2xl">This is the brief I would work from</h2>
                  <p className="text-[15px] text-[var(--text-2)]">Correct anything that is not right.</p>
                </div>
                <textarea
                  rows={6}
                  aria-label="Final design brief"
                  value={finalBrief}
                  onChange={(e) => setFinalBrief(e.target.value)}
                  className="w-full rounded-[10px] border border-[var(--field-border)] bg-[var(--bg)] p-4 text-base leading-relaxed text-ink-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                />
                {Boolean(reply.assumed?.length) && (
                  <p className="rounded-[8px] border border-[var(--edge-warning)] bg-[var(--tint-warning)] p-3 text-[15px] text-ink-900">
                    You did not say, so I assumed: {reply.assumed!.join('; ')}.
                  </p>
                )}
                {Boolean(reply.notes?.length) && (
                  <div className="space-y-1 text-[15px] text-[var(--text-2)]">
                    <p className="font-medium text-ink-900">Also noted for whoever builds it</p>
                    <ul className="list-disc space-y-1 pl-5">{reply.notes!.map((n) => <li key={n}>{n}</li>)}</ul>
                  </div>
                )}
                <Button size="lg" className="w-full sm:w-auto" loading={busy} disabled={!finalBrief.trim()} onClick={() => onComplete(finalBrief.trim())} rightIcon={<ArrowRight className="h-4 w-4" />}>
                  Check the rules and design it
                </Button>
              </div>
            )}
          </div>

          {turns.length > 0 && (
            <details className="border-t border-line" open={turns.length <= 3 || undefined}>
              <summary className="flex min-h-12 cursor-pointer items-center px-4 text-[15px] font-medium text-ink-900 sm:px-7">Your answers so far ({turns.length})</summary>
              <ol className="divide-y divide-[var(--border)] border-t border-line">
                {turns.map((t, i) => (
                  <li key={`${t.id}-${i}`}>
                    <button
                      type="button"
                      onClick={() => reopen(i)}
                      title="Change this answer"
                      className="group grid w-full cursor-pointer gap-x-6 gap-y-1 px-4 py-3 text-left text-[15px] transition-colors hover:bg-[var(--surface-2)] sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_1rem] sm:px-7"
                    >
                      <span className="text-[var(--text-2)]">{t.q}</span>
                      <span className={t.skipped ? 'text-[var(--muted)]' : 'text-ink-900'}>{t.skipped ? 'You choose for me' : t.a}</span>
                      <Pencil className="mt-1 hidden h-3.5 w-3.5 text-[var(--muted)] group-hover:text-ink-900 sm:block" aria-hidden="true" />
                    </button>
                  </li>
                ))}
              </ol>
            </details>
          )}
        </section>

        <aside className="overflow-hidden rounded-[14px] border border-line bg-surface lg:sticky lg:top-20" aria-label="What I know so far">
          {sheet && <div className="border-b border-line p-3"><PlotPreview prompt="" reading={sheet} /></div>}
          <div className="p-5">
            <h3 className="text-base font-semibold text-ink-900">What I know so far</h3>
            {reply?.summary?.length ? (
              <dl className="mt-2 divide-y divide-[var(--border)] text-[15px]">
                {reply.summary.map((r) => (
                  <div key={r.label} className="grid grid-cols-[6.25rem_1fr] gap-3 py-2.5">
                    <dt className="text-[var(--muted)]">{r.label}</dt>
                    <dd className="text-ink-900">{r.value}</dd>
                  </div>
                ))}
              </dl>
            ) : (
              <p className="mt-2 text-[15px] text-[var(--muted)]">Your plot is drawn here as soon as I know its size.</p>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
};
