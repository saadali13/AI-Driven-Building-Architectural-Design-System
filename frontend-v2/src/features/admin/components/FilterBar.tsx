import React, { useEffect, useState } from 'react';
import { Search, X } from 'lucide-react';
import { Card } from '../../../design-system';

export type DatePreset = 'today' | '7d' | '30d' | '90d' | 'custom' | '';

export interface FilterChip {
  key: string;
  label: string;
  onRemove: () => void;
}

export const FilterBar: React.FC<{
  search?: string;
  onSearchChange?: (q: string) => void;
  searchPlaceholder?: string;
  dateFrom?: string;
  dateTo?: string;
  onDateRangeChange?: (from: string, to: string) => void;
  chips?: FilterChip[];
  onClearAll?: () => void;
  children?: React.ReactNode;
}> = ({
  search = '',
  onSearchChange,
  searchPlaceholder = 'Search...',
  dateFrom = '',
  dateTo = '',
  onDateRangeChange,
  chips = [],
  onClearAll,
  children,
}) => {
  const [draftSearch, setDraftSearch] = useState(search);
  const [preset, setPreset] = useState<DatePreset>('');

  useEffect(() => {
    if (!onSearchChange) return;
    const t = window.setTimeout(() => {
      if (draftSearch !== search) {
        onSearchChange(draftSearch);
      }
    }, 300);
    return () => window.clearTimeout(t);
  }, [draftSearch, search, onSearchChange]);

  const applyPreset = (p: DatePreset) => {
    setPreset(p);
    if (!onDateRangeChange || p === 'custom' || p === '') return;
    const end = new Date();
    const start = new Date();
    if (p === '7d') start.setDate(end.getDate() - 7);
    if (p === '30d') start.setDate(end.getDate() - 30);
    if (p === '90d') start.setDate(end.getDate() - 90);
    onDateRangeChange(start.toISOString().slice(0, 10), end.toISOString().slice(0, 10));
  };

  return (
    <Card padding="md" className="rounded-[12px] bg-white space-y-3">
      <div className="flex flex-wrap items-center gap-2.5">
        {onSearchChange && (
          <div className="relative flex-1 min-w-[200px]">
            <Search className="h-3.5 w-3.5 text-[var(--text-2)] absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
            <input
              type="search"
              value={draftSearch}
              onChange={(e) => setDraftSearch(e.target.value)}
              placeholder={searchPlaceholder}
              aria-label={searchPlaceholder}
              className="w-full h-9 pl-8 pr-3 rounded-[8px] border border-[var(--border)] text-xs text-ink-900 focus:outline-none focus:ring-2 focus:ring-[var(--primary)]/20"
            />
          </div>
        )}
        {children}
        {onDateRangeChange && (
          <div className="flex flex-wrap items-center gap-1.5">
            {(['today', '7d', '30d', '90d', 'custom'] as const).map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => applyPreset(p)}
                className={`px-2.5 py-1.5 rounded-[6px] text-[11px] font-semibold border cursor-pointer ${
                  preset === p
                    ? 'bg-ink-900 text-white border-ink-900'
                    : 'bg-white text-[var(--text-2)] border-[var(--border)] hover:bg-[#FAF8F5]'
                }`}
              >
                {p === 'today' ? 'Today' : p === 'custom' ? 'Custom' : p.toUpperCase()}
              </button>
            ))}
            {preset === 'custom' && (
              <div className="flex items-center gap-1.5">
                <input
                  type="date"
                  value={dateFrom}
                  onChange={(e) => onDateRangeChange(e.target.value, dateTo)}
                  aria-label="From date"
                  className="h-8 px-2 rounded-[6px] border border-[var(--border)] text-[11px]"
                />
                <span className="text-[11px] text-[var(--text-2)]">to</span>
                <input
                  type="date"
                  value={dateTo}
                  onChange={(e) => onDateRangeChange(dateFrom, e.target.value)}
                  aria-label="To date"
                  className="h-8 px-2 rounded-[6px] border border-[var(--border)] text-[11px]"
                />
              </div>
            )}
          </div>
        )}
      </div>

      {chips.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 pt-1 border-t border-[var(--border)]">
          {chips.map((c) => (
            <span
              key={c.key}
              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#E6F4F1] text-[var(--primary)] text-[11px] font-medium"
            >
              {c.label}
              <button
                type="button"
                onClick={c.onRemove}
                aria-label={`Remove ${c.label} filter`}
                className="hover:text-ink-900 cursor-pointer"
              >
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
          {onClearAll && (
            <button
              type="button"
              onClick={() => {
                setDraftSearch('');
                onClearAll();
              }}
              className="text-[11px] font-semibold text-[var(--text-2)] hover:text-ink-900 ml-1 cursor-pointer"
            >
              Clear all
            </button>
          )}
        </div>
      )}
    </Card>
  );
};
