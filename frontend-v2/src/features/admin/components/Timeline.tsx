import React from 'react';
import { formatKarachiTime, formatRelativeTime } from './formatters';

export interface TimelineEntry {
  at: number | string;
  event: string;
  detail?: string;
  actor?: string;
}

export const Timeline: React.FC<{ items: TimelineEntry[]; emptyText?: string }> = ({
  items,
  emptyText = 'No events recorded yet.',
}) => {
  if (items.length === 0) {
    return <p className="text-xs text-[var(--text-2)]">{emptyText}</p>;
  }

  return (
    <ol className="relative border-l border-[var(--border)] ml-2 space-y-4 pl-4">
      {items.map((item, idx) => (
        <li key={`${String(item.at)}-${idx}`} className="relative">
          <span className="absolute -left-[21px] top-1 h-2.5 w-2.5 rounded-full bg-[var(--primary)] ring-4 ring-white" />
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <p className="text-xs font-semibold text-ink-900">{item.event}</p>
            <time
              dateTime={String(item.at)}
              title={formatKarachiTime(item.at)}
              className="text-[11px] font-mono text-[var(--text-2)]"
            >
              {formatRelativeTime(item.at)}
            </time>
          </div>
          {item.actor && <p className="text-[11px] font-mono text-[var(--text-2)] mt-0.5">{item.actor}</p>}
          {item.detail && <p className="text-xs text-[var(--text-2)] mt-1">{item.detail}</p>}
        </li>
      ))}
    </ol>
  );
};
