import React from 'react';
import { Link } from 'react-router-dom';
import { ShieldAlert, Compass, ArrowLeft, LockKeyhole, ServerCrash } from 'lucide-react';
import { Button, Card } from '../../design-system';
import { useAuth } from '../../auth/useAuth';
import { getRoleHomeRoute, ROLE_LABELS } from '../../auth/permissions';

export const UnauthorizedPage: React.FC = () => {
  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--ink)] flex items-center justify-center p-4">
      <Card padding="lg" className="max-w-md w-full text-center space-y-4 bg-[var(--surface-1)] border-[var(--border)]">
        <div className="mx-auto h-12 w-12 rounded-full bg-[var(--surface-2)] border border-[var(--border)] flex items-center justify-center text-[var(--accent)]">
          <LockKeyhole className="h-6 w-6" />
        </div>
        <div className="space-y-1">
          <p className="text-xs font-mono text-[var(--muted)]">ERROR 401</p>
          <h1 className="font-display text-4xl text-[var(--ink)] leading-[1.05]">Sign in required</h1>
          <p className="text-sm text-[var(--muted)] leading-relaxed">
            Your session has expired or you need to sign in before opening this workspace.
          </p>
        </div>
        <div className="pt-2 flex flex-col sm:flex-row gap-2 justify-center">
          <Link to="/login">
            <Button variant="primary">Sign in</Button>
          </Link>
          <Link to="/">
            <Button variant="secondary">Public home</Button>
          </Link>
        </div>
      </Card>
    </div>
  );
};

export const ForbiddenPage: React.FC<{ message?: string }> = ({ message }) => {
  const { user } = useAuth();
  const homePath = user ? getRoleHomeRoute(user.role) : '/login';

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--ink)] flex items-center justify-center p-4">
      <Card padding="lg" className="max-w-md w-full text-center space-y-4 bg-[var(--surface-1)] border-[var(--border)]">
        <div className="mx-auto h-12 w-12 rounded-full bg-red-500/10 border border-red-500/30 flex items-center justify-center text-danger">
          <ShieldAlert className="h-6 w-6" />
        </div>
        <div className="space-y-1">
          <p className="text-xs font-mono text-danger">Error 403: not authorised</p>
          <h1 className="font-display text-4xl text-[var(--ink)] leading-[1.05]">Access denied</h1>
          <p className="text-sm text-[var(--muted)] leading-relaxed">
            {message ||
              (user
                ? `Your current account (${ROLE_LABELS[user.role]}) does not have permission to view this page.`
                : 'You do not have permission to view this page.')}
          </p>
        </div>
        <div className="pt-2 flex flex-col sm:flex-row gap-2 justify-center">
          <Link to={homePath}>
            <Button variant="primary" leftIcon={<ArrowLeft className="h-4 w-4" />}>
              Go to my dashboard
            </Button>
          </Link>
          <Link to="/">
            <Button variant="secondary">Public home</Button>
          </Link>
        </div>
      </Card>
    </div>
  );
};

export const NotFoundPage: React.FC = () => {
  const { user } = useAuth();
  const homePath = user ? getRoleHomeRoute(user.role) : '/';

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--ink)] flex items-center justify-center p-4">
      <Card padding="lg" className="max-w-md w-full text-center space-y-4 bg-[var(--surface-1)] border-[var(--border)]">
        <div className="mx-auto h-12 w-12 rounded-full bg-[var(--surface-2)] border border-[var(--border)] flex items-center justify-center text-[var(--accent)]">
          <Compass className="h-6 w-6" />
        </div>
        <div className="space-y-1">
          <p className="text-xs font-mono text-[var(--muted)]">ERROR 404</p>
          <h1 className="font-display text-4xl text-[var(--ink)] leading-[1.05]">Page not found</h1>
          <p className="text-sm text-[var(--muted)]">
            The route you entered does not exist in ArchiCraft AI Studio.
          </p>
        </div>
        <div className="pt-2 flex justify-center gap-2">
          <Link to={homePath}>
            <Button variant="primary">Return to safety</Button>
          </Link>
        </div>
      </Card>
    </div>
  );
};

export const ServerErrorPage: React.FC<{ onRetry?: () => void }> = ({ onRetry }) => {
  const { user } = useAuth();
  const homePath = user ? getRoleHomeRoute(user.role) : '/';

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--ink)] flex items-center justify-center p-4">
      <Card padding="lg" className="max-w-md w-full text-center space-y-4 bg-[var(--surface-1)] border-[var(--border)]">
        <div className="mx-auto h-12 w-12 rounded-full bg-red-500/10 border border-red-500/30 flex items-center justify-center text-danger">
          <ServerCrash className="h-6 w-6" />
        </div>
        <div className="space-y-1">
          <p className="text-xs font-mono text-danger">ERROR 500</p>
          <h1 className="font-display text-4xl text-[var(--ink)] leading-[1.05]">Something went wrong</h1>
          <p className="text-sm text-[var(--muted)] leading-relaxed">
            An unexpected error interrupted this studio view. Try reloading or return to your dashboard.
          </p>
        </div>
        <div className="pt-2 flex flex-col sm:flex-row gap-2 justify-center">
          {onRetry ? (
            <Button variant="primary" onClick={onRetry}>Try again</Button>
          ) : (
            <Link to={homePath}>
              <Button variant="primary">Go to dashboard</Button>
            </Link>
          )}
          <Link to="/">
            <Button variant="secondary">Public home</Button>
          </Link>
        </div>
      </Card>
    </div>
  );
};
