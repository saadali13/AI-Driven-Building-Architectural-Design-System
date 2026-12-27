import React, { useState } from 'react';
import { AlertTriangle, Plus } from 'lucide-react';
import { Button, Skeleton } from '../../design-system';
import type { BriefChipItem } from './liveBriefChips';

/** What the design works out by itself when the brief does not say it. */
const DECIDED: Record<string, string> = {
  baths: 'One with each bedroom where it fits',
  facing: 'Not needed; turns the north arrow',
  cars: 'As many as the frontage allows',
  authority: 'Needed: it sets the by-laws',
};

interface Props {
  chips: BriefChipItem[];
  idle: boolean;
  loading: boolean;
  onAdd: (phrase: string) => void;
}

export const BriefChecklist: React.FC<Props> = ({ chips, idle, loading, onAdd }) => {
  const [open, setOpen] = useState<string | null>(null);
  const [text, setText] = useState('');
  if (loading) {
    return (
      <div className="space-y-2" aria-busy="true">
        <Skeleton className="h-6 w-full rounded-[6px]" />
        <Skeleton className="h-6 w-5/6 rounded-[6px]" />
        <Skeleton className="h-6 w-4/6 rounded-[6px]" />
      </div>
    );
  }
  const conflicts = chips.filter((c) => c.status === 'conflict');
  return (
    <div className="space-y-3">
      {conflicts.map((c) => (
        <div key={c.id} role="alert" className="flex gap-2 rounded-[10px] border border-[var(--danger)]/40 bg-[var(--danger)]/10 p-3 text-sm text-[var(--ink)]">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--danger)]" aria-hidden="true" />
          <span className="min-w-0 break-words">
            <strong className="font-semibold">{c.label}: </strong>
            {c.reason || 'this does not fit the rest of the brief.'}
          </span>
        </div>
      ))}
      {idle ? null : (
        <dl className="divide-y divide-[var(--border)]">
          {chips.filter((c) => c.status !== 'conflict').map((c) => (
            <div key={c.id} className="py-2">
              <div className="flex items-baseline gap-3">
                <dt className="w-24 shrink-0 text-xs text-[var(--muted)]">{c.label}</dt>
                <dd className={`min-w-0 flex-1 break-words text-sm ${c.status === 'found' ? 'text-[var(--ink)]' : 'text-[var(--muted)]'}`}>
                  {c.status === 'found' ? c.value : DECIDED[c.id] || 'Not set'}
                </dd>
                {c.status === 'missing' && (
                  <button
                    type="button"
                    aria-expanded={open === c.id}
                    onClick={() => {
                      setOpen(open === c.id ? null : c.id);
                      setText('');
                    }}
                    className="inline-flex shrink-0 items-center gap-0.5 rounded-[6px] px-1.5 py-1 text-xs font-semibold text-[var(--accent)] hover:underline cursor-pointer"
                  >
                    <Plus className="h-3 w-3" aria-hidden="true" /> Add
                  </button>
                )}
              </div>
              {open === c.id && (
                <form
                  className="mt-2 flex items-center gap-2"
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (!text.trim()) return;
                    onAdd(text);
                    setOpen(null);
                    setText('');
                  }}
                >
                  <input
                    type="text"
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                    placeholder={c.placeholder}
                    aria-label={c.label}
                    autoFocus
                    className="h-10 min-w-0 flex-1 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] px-3 text-sm text-[var(--ink)] placeholder:text-[var(--muted-2)]"
                  />
                  <Button type="submit" variant="secondary" size="sm">Add</Button>
                </form>
              )}
            </div>
          ))}
        </dl>
      )}
    </div>
  );
};
