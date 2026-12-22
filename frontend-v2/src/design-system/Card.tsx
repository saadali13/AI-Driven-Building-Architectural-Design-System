import React from 'react';

export interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  padding?: 'none' | 'sm' | 'md' | 'lg';
}

const padMap = {
  none: '',
  sm: 'p-4',
  md: 'p-5',
  lg: 'p-6',
};

export const Card: React.FC<CardProps> = ({
  padding = 'md',
  className = '',
  children,
  ...rest
}) => (
  <div
    className={`bg-surface border border-line rounded-[10px] ${padMap[padding]} ${className}`}
    {...rest}
  >
    {children}
  </div>
);

export type BadgeTone = 'neutral' | 'accent' | 'success' | 'warning' | 'danger' | 'ink';

const toneClasses: Record<BadgeTone, string> = {
  neutral: 'bg-paper text-ink-700 border-line',
  accent: 'bg-accent-soft text-accent border-accent/25',
  success: 'bg-[color-mix(in_srgb,var(--success)_12%,transparent)] text-success border-[color-mix(in_srgb,var(--success)_30%,transparent)]',
  warning: 'bg-[color-mix(in_srgb,var(--warning)_12%,transparent)] text-warning border-[color-mix(in_srgb,var(--warning)_30%,transparent)]',
  danger: 'bg-[color-mix(in_srgb,var(--danger)_12%,transparent)] text-danger border-[color-mix(in_srgb,var(--danger)_30%,transparent)]',
  ink: 'bg-[var(--text)] text-[var(--bg)] border-transparent',
};

export const Badge: React.FC<{
  tone?: BadgeTone;
  children: React.ReactNode;
  className?: string;
}> = ({ tone = 'neutral', children, className = '' }) => (
  <span
    className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border ${toneClasses[tone]} ${className}`}
  >
    {children}
  </span>
);
