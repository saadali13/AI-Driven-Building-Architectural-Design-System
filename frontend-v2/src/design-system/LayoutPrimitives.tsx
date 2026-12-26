import React from 'react';
import { Check } from 'lucide-react';
import Counter from '../components/reactbits/Counter/Counter';
import SpotlightCard from '../components/reactbits/SpotlightCard/SpotlightCard';
import { useTheme } from './theme';

export type EmptyStateVariant = 'plan' | 'house' | 'inbox' | 'document';

const BlueprintSvg: React.FC<{ variant: EmptyStateVariant }> = ({ variant }) => {
  if (variant === 'house') {
    return (
      <svg viewBox="0 0 64 48" className="w-16 h-12" fill="none" aria-hidden="true">
        <path
          d="M8 24 L32 8 L56 24 M14 20 V42 H50 V20 M26 42 V28 H38 V42"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="blueprint-stroke text-accent"
        />
      </svg>
    );
  }
  if (variant === 'inbox') {
    return (
      <svg viewBox="0 0 64 48" className="w-16 h-12" fill="none" aria-hidden="true">
        <path
          d="M10 14 H54 V38 H10 Z M10 14 L32 28 L54 14"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="blueprint-stroke text-accent"
        />
      </svg>
    );
  }
  if (variant === 'document') {
    return (
      <svg viewBox="0 0 64 48" className="w-16 h-12" fill="none" aria-hidden="true">
        <path
          d="M18 6 H40 L48 14 V42 H18 Z M40 6 V14 H48 M24 22 H42 M24 29 H42 M24 36 H34"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="blueprint-stroke text-accent"
        />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 64 48" className="w-16 h-12" fill="none" aria-hidden="true">
      <path
        d="M8 8 H56 V40 H8 Z M8 22 H34 V40 M34 8 V26 H56"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="blueprint-stroke text-accent"
      />
    </svg>
  );
};

export const EmptyState: React.FC<{
  icon?: React.ReactNode;
  variant?: EmptyStateVariant;
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ icon, variant = 'plan', title, description, action }) => (
  <div className="flex flex-col items-center justify-center text-center py-12 px-6 bg-surface border border-dashed border-line rounded-[10px]">
    <div className="mb-3 flex flex-col items-center">
      <BlueprintSvg variant={variant} />
      {icon && (
        <span className="sr-only">{icon}</span>
      )}
    </div>
    <h3 className="text-sm font-semibold text-ink-900">{title}</h3>
    <p className="text-xs text-slate-500 max-w-md mt-1 leading-relaxed">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const Skeleton: React.FC<{ className?: string }> = ({ className = 'h-4 w-full' }) => (
  <div className={`animate-pulse skeleton-shimmer rounded-[6px] bg-line/70 ${className}`} aria-hidden="true" />
);

export const PageHeader: React.FC<{
  title: string;
  description?: string;
  badge?: React.ReactNode;
  actions?: React.ReactNode;
}> = ({ title, description, badge, actions }) => (
  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-5 border-b border-line mb-6">
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-2.5">
        <h1 className="font-display text-2xl sm:text-3xl text-ink-900">{title}</h1>
        {badge}
      </div>
      {description && <p className="text-sm text-slate-500">{description}</p>}
    </div>
    {actions && <div className="flex flex-wrap items-center gap-2.5 shrink-0">{actions}</div>}
  </div>
);

export const StatCard: React.FC<{
  label: string;
  value: string | number;
  hint?: string;
  icon?: React.ReactNode;
}> = ({ label, value, hint, icon }) => {
  const { resolved } = useTheme();
  return (
    <SpotlightCard
      theme={resolved}
      spotlightColor={resolved === 'dark' ? 'rgba(194, 231, 107, 0.10)' : 'rgba(15, 118, 110, 0.16)'}
      intensity={0.16}
      borderGlow={0.45}
      className="!rounded-[10px] !p-4 border border-line bg-surface transition-transform duration-[120ms] ease-out hover:-translate-y-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-1">
          <p className="text-xs font-medium text-slate-500">{label}</p>
          <div className="text-2xl font-bold text-ink-900 tabular-nums">
            {typeof value === 'number' && Number.isFinite(value) ? (
              <Counter value={value} fontSize={24} fontWeight={700} motionBlur={false} />
            ) : (
              value
            )}
          </div>
          {hint && <p className="text-[11px] text-slate-500">{hint}</p>}
        </div>
        {icon && (
          <div className="p-2 rounded-[6px] bg-paper text-slate-500 shrink-0">{icon}</div>
        )}
      </div>
    </SpotlightCard>
  );
};

export const Stepper: React.FC<{
  steps: string[];
  currentStep: number; // 0-indexed
}> = ({ steps, currentStep }) => (
  <nav aria-label="Progress" className="w-full">
    <ol className="flex items-center justify-between gap-2">
      {steps.map((label, idx) => {
        const done = idx < currentStep;
        const active = idx === currentStep;
        return (
          <li key={label} className="flex-1 flex items-center gap-2 min-w-0">
            <span
              aria-current={active ? 'step' : undefined}
              className={`h-6 w-6 rounded-full text-xs font-semibold flex items-center justify-center shrink-0 border ${
                done
                  ? 'bg-paper text-ink-900 border-line'
                  : active
                  ? 'bg-accent text-on-accent border-accent'
                  : 'bg-surface text-slate-500 border-line'
              }`}
            >
              {done ? <Check className="h-3.5 w-3.5" /> : idx + 1}
            </span>
            <span
              className={`text-xs truncate ${
                active ? 'font-semibold text-ink-900' : 'text-slate-500'
              }`}
            >
              {label}
            </span>
            {idx < steps.length - 1 && (
              <div className={`hidden sm:block flex-1 h-px ${done ? 'bg-slate-500' : 'bg-line'}`} />
            )}
          </li>
        );
      })}
    </ol>
  </nav>
);
