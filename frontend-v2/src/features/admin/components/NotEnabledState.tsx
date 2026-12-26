import React from 'react';
import { Link } from 'react-router-dom';
import { ServerOff, RefreshCw, AlertTriangle, ShieldAlert } from 'lucide-react';
import { Button, Card, Skeleton } from '../../../design-system';
import { ForbiddenPage } from '../../auth/ErrorPages';
import { ScopeRequiredState } from '../scopes';
import type { AdminScope } from '../scopeUtils';
import { AdminQueryState } from '../useAdminQuery';

export const NotEnabledState: React.FC<{
  endpoint: string;
  onRetry?: () => void;
}> = ({ endpoint, onRetry }) => (
  <Card padding="lg" className="rounded-[12px] border-[var(--border)] bg-white max-w-xl mx-auto text-center space-y-3 my-6">
    <div className="mx-auto h-11 w-11 rounded-full bg-[#FAF8F5] border border-[var(--border)] flex items-center justify-center text-[var(--text-2)]">
      <ServerOff className="h-5 w-5" aria-hidden="true" />
    </div>
    <div className="space-y-1">
      <h2 className="text-sm font-bold text-ink-900">Not enabled on the server yet</h2>
      <p className="text-xs text-[var(--text-2)] leading-relaxed">
        This admin endpoint is not active on the running backend server yet. No placeholder or simulated data is shown.
      </p>
      <p className="text-[11px] font-mono text-[var(--text-2)] pt-1 break-all">{endpoint}</p>
    </div>
    {onRetry && (
      <div className="pt-1">
        <Button variant="secondary" size="sm" onClick={onRetry} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
          Retry
        </Button>
      </div>
    )}
  </Card>
);

export const TwoFactorRequiredState: React.FC = () => (
  <Card padding="lg" className="rounded-[12px] border-[var(--border)] bg-[var(--surface)] max-w-xl mx-auto text-center space-y-3 my-6">
    <div className="mx-auto h-11 w-11 rounded-full bg-[#C2E76B]/15 border border-[#C2E76B]/35 flex items-center justify-center text-[#C2E76B]">
      <ShieldAlert className="h-5 w-5" aria-hidden="true" />
    </div>
    <div className="space-y-1.5">
      <h2 className="text-sm font-bold text-ink-900">Two-step sign-in needed</h2>
      <p className="text-xs text-[var(--text-2)] leading-relaxed">
        Two-step sign-in needed: administrators must sign in with an authenticator code. Set it up in Settings &gt; Security, then sign out and sign in again.
      </p>
    </div>
    <div className="pt-1">
      <Link
        to="/admin/security"
        className="inline-flex items-center justify-center rounded-lg bg-[#C2E76B] px-3.5 py-2 text-xs font-semibold text-[#0C1115] hover:brightness-95 transition"
      >
        Open Settings &gt; Security
      </Link>
    </div>
  </Card>
);

export function AdminStateGate<T>({
  query,
  skeletonRows = 3,
  children,
}: {
  query: AdminQueryState<T>;
  skeletonRows?: number;
  children: (data: T) => React.ReactNode;
}) {
  if (query.loading && !query.data) {
    return (
      <div className="space-y-3" aria-busy="true">
        {Array.from({ length: skeletonRows }).map((_, i) => (
          <Skeleton key={i} className="h-24 w-full rounded-[12px]" />
        ))}
      </div>
    );
  }
  if (query.forbidden) {
    if (query.error?.twoFactorRequired) {
      return <TwoFactorRequiredState />;
    }
    if (query.error?.requiredScope) {
      return <ScopeRequiredState scope={query.error.requiredScope as AdminScope} />;
    }
    return <ForbiddenPage message="This area is for administrators" />;
  }
  if (query.notEnabled) {
    return <NotEnabledState endpoint={query.endpoint} onRetry={query.refetch} />;
  }
  if (query.error) {
    return (
      <Card padding="lg" className="rounded-[12px] border-red-200 bg-red-50 max-w-xl mx-auto text-center space-y-3 my-6">
        <AlertTriangle className="h-6 w-6 text-[var(--danger)] mx-auto" aria-hidden="true" />
        <p className="text-xs text-[var(--danger)] font-medium">{query.error.message}</p>
        <Button variant="secondary" size="sm" onClick={query.refetch} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
          Retry
        </Button>
      </Card>
    );
  }
  if (!query.data) return null;
  return <>{children(query.data)}</>;
}
