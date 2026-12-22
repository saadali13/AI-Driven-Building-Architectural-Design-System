import React from 'react';
import { AlertTriangle, Check, Sparkles, X } from 'lucide-react';

export interface PromptImproveOption {
  label: string;
  text: string;
}

export interface PromptImproveUnderstood {
  topic: string;
  label: string;
  value: string;
}

export interface PromptImproveAssistData {
  understood?: PromptImproveUnderstood[];
  options?: PromptImproveOption[];
  warnings?: string[];
  note?: string;
}

interface PromptImproveBoxProps {
  data: PromptImproveAssistData | null;
  error?: string | null;
  stale?: boolean;
  onSelect: (text: string) => void;
  onDismiss: () => void;
}

export const PromptImproveBox: React.FC<PromptImproveBoxProps> = ({
  data,
  error,
  stale = false,
  onSelect,
  onDismiss,
}) => {
  if (!data && !error) return null;

  const understood = data?.understood ?? [];
  const options = data?.options ?? [];
  const warnings = data?.warnings ?? [];

  return (
    <div
      className="rounded-xl border border-line bg-[var(--surface-1)] p-3 space-y-2.5 text-xs"
      role="region"
      aria-label="AI prompt suggestions"
    >
      <div className="flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 font-semibold text-ink-900">
          <Sparkles className="h-3.5 w-3.5 text-accent" />
          Improve with AI
        </span>
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss suggestions"
          className="p-1 rounded-md text-[var(--muted)] hover:text-ink-900 hover:bg-[var(--surface-2)] cursor-pointer"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>

      {stale && (
        <p role="status" className="text-[11px] font-medium text-ink-900 bg-[var(--tint-warning)] border border-[var(--edge-warning)] rounded-lg px-2.5 py-1.5">
          Brief changed — press Improve again
        </p>
      )}

      {error && (
        <p role="alert" className="text-[11px] text-danger bg-[var(--tint-danger)] border border-[var(--edge-danger)] rounded-lg px-2.5 py-1.5">
          {error}
        </p>
      )}

      {understood.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] text-[var(--muted)] font-medium">Understood:</span>
          {understood.map((item) => (
            <span
              key={`${item.topic}-${item.value}`}
              className="inline-flex items-center gap-1 rounded-md bg-[var(--surface-2)] border border-line px-2 py-0.5 text-[11px] text-ink-800"
            >
              <span className="font-semibold text-[var(--muted)]">{item.label}:</span>
              <span>{item.value}</span>
            </span>
          ))}
        </div>
      )}

      {warnings.length > 0 && (
        <div className="space-y-1">
          {warnings.map((w, idx) => (
            <p
              key={idx}
              className="flex items-start gap-1.5 text-[11px] text-ink-900 bg-[var(--tint-warning)] border border-[var(--edge-warning)] rounded-lg px-2.5 py-1.5"
            >
              <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5 text-[var(--warning)]" />
              <span>{w}</span>
            </p>
          ))}
        </div>
      )}

      {options.length > 0 && (
        <div className="space-y-1.5">
          <p className="text-[11px] text-[var(--muted)]">Pick an option to fill your box (nothing is submitted automatically):</p>
          <div className="grid gap-1.5">
            {options.map((opt, idx) => (
              <button
                key={`${opt.label}-${idx}`}
                type="button"
                onClick={() => onSelect(opt.text)}
                className="group text-left rounded-lg border border-line bg-[var(--surface-2)] hover:border-accent hover:bg-[var(--surface-3)] px-3 py-2 transition-colors cursor-pointer"
              >
                <div className="flex items-center justify-between gap-2 mb-0.5">
                  <span className="text-[10px] font-semibold uppercase tracking-wide text-accent">
                    {opt.label}
                  </span>
                  <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-[var(--muted)] group-hover:text-accent">
                    <Check className="h-3 w-3" /> Use
                  </span>
                </div>
                <p className="text-xs text-ink-900 leading-relaxed whitespace-pre-wrap">{opt.text}</p>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
