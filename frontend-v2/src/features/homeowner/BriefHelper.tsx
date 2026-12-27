import React from 'react';
import { CheckCircle2 } from 'lucide-react';
import { Button } from '../../design-system';
import { KEY_DETAILS, knownDetails, nextStep } from './briefText';

/** Under the writing box: how much is said, and the next open question with answers that write themselves in. */
export const BriefHelper: React.FC<{ value: string; onChange: (next: string) => void; onReady: () => void; busy?: boolean }> = ({ value, onChange, onReady, busy }) => {
  const known = knownDetails(value);
  const done = KEY_DETAILS.filter((k) => known[k]).length;
  const next = nextStep(value);
  return (
    <div className="rounded-[12px] bg-[var(--surface-2)] p-3.5" data-testid="brief-helper">
      <div className="flex items-center gap-3">
        <div className="flex flex-1 gap-1" role="progressbar" aria-valuemin={0} aria-valuemax={KEY_DETAILS.length} aria-valuenow={done} aria-label="Key details in your brief">
          {KEY_DETAILS.map((k, i) => (
            <span key={k} className={`h-1.5 flex-1 rounded-full ${i < done ? 'bg-[var(--accent)]' : 'bg-[var(--border)]'}`} />
          ))}
        </div>
        <span className="shrink-0 text-xs tabular-nums text-[var(--muted)]">{done} of {KEY_DETAILS.length} key details</span>
      </div>
      {next ? (
        <div className="mt-3" aria-live="polite">
          <p className="mb-2 text-sm font-medium text-[var(--ink)]">{next.ask}</p>
          <div className="flex flex-wrap gap-2">
            {next.picks.map((p) => (
              <button
                key={p.label}
                type="button"
                onClick={() => onChange(p.apply(value))}
                className="min-h-10 rounded-full border border-[var(--border)] bg-[var(--surface-1)] px-3.5 text-sm text-[var(--ink)] transition-colors hover:border-[var(--accent)] cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)]"
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>
      ) : (
        <div className="mt-3 space-y-3">
          <p className="flex items-start gap-2 text-sm text-[var(--ink)]">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent)]" aria-hidden="true" />
            Everything needed is here. Add any wish of your own, or prepare the brief.
          </p>
          {/* on a phone the summary with the main button is far below: no need to look for it */}
          <Button type="button" variant="primary" className="w-full lg:hidden" loading={busy} onClick={onReady}>Prepare design brief</Button>
        </div>
      )}
    </div>
  );
};
