import React from 'react';
import { RefreshCw } from 'lucide-react';
import { Button } from './Button';

export interface ErrorBannerProps {
  message?: string | null;
  onRetry?: () => void;
  action?: React.ReactNode;
  className?: string;
}

export const ErrorBanner: React.FC<ErrorBannerProps> = ({
  message,
  onRetry,
  action,
  className = '',
}) => {
  if (!message) return null;
  return (
    <div
      role="alert"
      className={`rounded-[8px] border border-[var(--danger)]/40 bg-[var(--danger)]/10 px-4 py-2.5 text-xs text-[var(--danger)] flex flex-wrap items-center justify-between gap-3 ${className}`}
    >
      <div className="flex flex-wrap items-center gap-2 min-w-0">
        <span>{message}</span>
        {action}
      </div>
      {onRetry && (
        <Button
          type="button"
          variant="secondary"
          size="sm"
          leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
          onClick={onRetry}
        >
          Try again
        </Button>
      )}
    </div>
  );
};
