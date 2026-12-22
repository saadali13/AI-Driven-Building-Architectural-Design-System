import React, { useId } from 'react';

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  hint?: string;
  rightAdornment?: React.ReactNode;
}

export const Input: React.FC<InputProps> = ({
  label,
  error,
  hint,
  rightAdornment,
  id,
  className = '',
  ...rest
}) => {
  const autoId = useId();
  const inputId = id || autoId;
  const errorId = `${inputId}-error`;
  const hintId = `${inputId}-hint`;

  return (
    <div className="space-y-1.5">
      {label && (
        <label htmlFor={inputId} className="block text-xs font-medium text-ink-700">
          {label}
          {rest.required && <span className="text-danger ml-0.5" aria-hidden="true">*</span>}
        </label>
      )}
      <div className="relative">
        <input
          id={inputId}
          aria-invalid={!!error || undefined}
          aria-describedby={error ? errorId : hint ? hintId : undefined}
          className={`w-full rounded-[6px] border bg-[var(--bg)] px-3 py-2.5 min-h-10 text-sm text-ink-900 placeholder:text-[var(--muted)] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40 focus-visible:border-accent disabled:bg-paper disabled:text-slate-500 disabled:cursor-not-allowed ${
            error ? 'border-danger focus-visible:ring-danger' : 'border-[var(--field-border)]'
          } ${rightAdornment ? 'pr-10' : ''} ${className}`}
          {...rest}
        />
        {rightAdornment && (
          <div className="absolute inset-y-0 right-2 flex items-center">{rightAdornment}</div>
        )}
      </div>
      {error && (
        <p id={errorId} role="alert" className="text-xs text-danger font-medium">
          {error}
        </p>
      )}
      {!error && hint && (
        <p id={hintId} className="text-xs text-slate-500">
          {hint}
        </p>
      )}
    </div>
  );
};
