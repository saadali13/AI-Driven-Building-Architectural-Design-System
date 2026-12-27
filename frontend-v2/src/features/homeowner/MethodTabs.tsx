import React from 'react';
import { ListChecks, MessagesSquare, PenLine } from 'lucide-react';

export type InputMethod = 'prompt' | 'form' | 'interview';

const TABS: { id: InputMethod; label: string; short: string; about: string; Icon: typeof PenLine }[] = [
  { id: 'prompt', label: 'Write brief', short: 'Write', about: 'Say it in your own words, or tap the answers.', Icon: PenLine },
  { id: 'form', label: 'Guided form', short: 'Form', about: 'Six short steps. Your plot is drawn as you go.', Icon: ListChecks },
  { id: 'interview', label: 'AI interview', short: 'Interview', about: 'Answer questions like with an architect.', Icon: MessagesSquare },
];

/** The three ways to describe a house. All three end in the same brief. */
export const MethodTabs: React.FC<{ method: InputMethod; onChange: (m: InputMethod) => void }> = ({ method, onChange }) => (
  <div role="tablist" aria-label="Design input method" className="grid grid-cols-3 gap-2 sm:gap-3">
    {TABS.map(({ id, label, short, about, Icon }) => {
      const on = method === id;
      return (
        <button
          key={id}
          role="tab"
          type="button"
          aria-selected={on}
          aria-label={label}
          onClick={() => onChange(id)}
          className={`flex min-h-12 flex-col items-center gap-1.5 rounded-[14px] border p-3 text-center transition-colors cursor-pointer sm:flex-row sm:items-start sm:gap-3 sm:p-4 sm:text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)] ${
            on ? 'border-[var(--accent)] bg-[var(--accent-soft)]' : 'border-[var(--border)] bg-[var(--surface-1)] hover:border-[var(--muted)]'
          }`}
        >
          <Icon className={`h-5 w-5 shrink-0 sm:mt-0.5 ${on ? 'text-[var(--accent)]' : 'text-[var(--muted)]'}`} aria-hidden="true" />
          <span className="min-w-0">
            <span className="block text-sm font-semibold text-[var(--ink)]">
              <span className="sm:hidden">{short}</span>
              <span className="hidden sm:inline">{label}</span>
            </span>
            <span className="mt-0.5 hidden text-xs leading-snug text-[var(--muted)] sm:block">{about}</span>
          </span>
        </button>
      );
    })}
  </div>
);
