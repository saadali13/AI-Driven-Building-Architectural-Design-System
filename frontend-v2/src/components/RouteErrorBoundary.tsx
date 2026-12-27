import React from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';
import { Button, Card } from '../design-system';

interface RouteErrorBoundaryState {
  hasError: boolean;
}

export class RouteErrorBoundary extends React.Component<
  { children: React.ReactNode },
  RouteErrorBoundaryState
> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(): RouteErrorBoundaryState {
    return { hasError: true };
  }

  componentDidCatch(error: unknown) {
    // After an update of the site an open tab still asks for the old files: load the new version, once.
    const text = String((error as Error)?.message || error);
    if (!/dynamically imported module|module script failed|importing a module/i.test(text)) return;
    try {
      const last = Number(sessionStorage.getItem('archicraft_reloaded') || 0);
      if (Date.now() - last < 60_000) return;
      sessionStorage.setItem('archicraft_reloaded', String(Date.now()));
    } catch {
      return; // no storage: leave the choice to the visitor, never loop
    }
    window.location.reload();
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-[60vh] bg-canvas flex items-center justify-center p-4">
          <Card padding="lg" className="max-w-md w-full text-center space-y-4">
            <div className="mx-auto h-12 w-12 rounded-full bg-red-50 border border-red-200 flex items-center justify-center text-danger">
              <AlertTriangle className="h-6 w-6" aria-hidden="true" />
            </div>
            <div className="space-y-1">
              <h1 className="text-lg font-bold text-ink-900">Something went wrong</h1>
              <p className="text-xs text-slate-500 leading-relaxed">
                This page ran into an unexpected problem. Reload the page to try again.
              </p>
            </div>
            <div className="flex justify-center gap-2 pt-1">
              <Button
                variant="primary"
                size="sm"
                leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
                onClick={() => window.location.reload()}
              >
                Reload page
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => window.location.assign('/')}
              >
                Go home
              </Button>
            </div>
          </Card>
        </div>
      );
    }
    return this.props.children;
  }
}
