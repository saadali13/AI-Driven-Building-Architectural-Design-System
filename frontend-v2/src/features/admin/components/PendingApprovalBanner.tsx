import React from 'react';
import { Clock } from 'lucide-react';
import { Card } from '../../../design-system';

export const PendingApprovalBanner: React.FC<{
  pendingChangeId?: string | number | null;
  message?: string;
  onDismiss?: () => void;
}> = ({ pendingChangeId, message, onDismiss }) => {
  if (!pendingChangeId && !message) return null;
  return (
    <Card
      padding="sm"
      role="status"
      aria-live="polite"
      className="rounded-[12px] bg-amber-50 border-amber-200 flex items-center justify-between gap-3 text-xs text-amber-900"
    >
      <div className="flex items-center gap-2.5">
        <Clock className="h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
        <span>
          {message ||
            'Submitted for two-person approval. Another administrator with the required scope must approve this change before it takes effect.'}
          {pendingChangeId ? (
            <span className="ml-2 font-mono font-semibold">#{String(pendingChangeId)}</span>
          ) : null}
        </span>
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          className="text-[11px] font-semibold text-amber-800 hover:underline cursor-pointer shrink-0"
        >
          Dismiss
        </button>
      )}
    </Card>
  );
};
