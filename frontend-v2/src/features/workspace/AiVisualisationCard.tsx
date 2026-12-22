import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Download, RefreshCw, Sparkles } from 'lucide-react';
import { Badge, Button, Card } from '../../design-system';
import RefineFrame from '../../components/reactbits/RefineFrame/RefineFrame';
import { secureFetch } from '../../services/csrf';
import { useAuth } from '../../auth/useAuth';

export interface AiVisualisationCardProps {
  projectId: string;
  kind: 'elevation' | '3d';
  beforeImageUrl?: string;
}

export const AiVisualisationCard: React.FC<AiVisualisationCardProps> = ({
  projectId,
  kind,
  beforeImageUrl,
}) => {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';

  const [loading, setLoading] = useState(false);
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [splitPct, setSplitPct] = useState(50);
  const autoTriggeredFor = useRef<string | null>(null);

  const runVisualisation = useCallback(
    async (regenerate = false, cachedOnly = false) => {
      if (!projectId) return;
      setLoading(true);
      setError(null);
      try {
        const res = await secureFetch('/api/design/photoreal', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
          body: JSON.stringify({ project_id: projectId, kind, regenerate, cached_only: cachedOnly }),
        });
        const data = await res.json().catch(() => ({}));
        if (data?.not_cached) return; // nothing made yet: wait for the user to click (each new picture costs credits)
        if (!res.ok || !data?.success) {
          const isUnavailable = Boolean(data?.quota_problem || data?.key_problem);
          if (isUnavailable && !isAdmin) {
            setError('AI pictures are not available right now');
          } else {
            setError(data?.error || 'Could not generate AI visualisation.');
          }
          return;
        }
        setUrl(data.url || null);
      } catch (err: any) {
        setError(err?.message || 'Could not generate AI visualisation.');
      } finally {
        setLoading(false);
      }
    },
    [projectId, kind, isAdmin]
  );

  useEffect(() => {
    const key = `${projectId}:${kind}`;
    if (!projectId || autoTriggeredFor.current === key) return;
    autoTriggeredFor.current = key;
    // only show a picture made before; a new one is made only when the user clicks (saves Gemini credits)
    void runVisualisation(false, true);
  }, [projectId, kind, runVisualisation]);

  return (
    <Card padding="md" className="space-y-3 border-[var(--border)] bg-[var(--surface-1)]">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={loading || !projectId}
            leftIcon={<Sparkles className="h-3.5 w-3.5" />}
            onClick={() => void runVisualisation(false)}
          >
            AI visualisation
          </Button>
          <Badge tone="neutral">
            AI visualisation - for ideas only; the drawings are the design
          </Badge>
        </div>

        {url && (
          <div className="flex items-center gap-2">
            <a
              href={url}
              download={`photoreal-${kind}-${projectId}.png`}
              className="inline-flex items-center gap-1.5 rounded-[8px] border border-[var(--border)] px-3 py-1.5 text-xs font-medium text-[var(--ink)] hover:border-[var(--accent)]"
            >
              <Download className="h-3.5 w-3.5" />
              <span>Download</span>
            </a>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={loading}
              leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
              onClick={() => void runVisualisation(true)}
            >
              Try again
            </Button>
          </div>
        )}
      </div>

      {(loading || error || url) && (
        <div className="space-y-2">
          <RefineFrame
            status={loading ? 'generating' : error ? 'error' : 'complete'}
            src={url ?? undefined}
            alt={`AI visualisation (${kind})`}
            aspectRatio="16 / 9"
            width="100%"
            statusLabel="Creating a realistic picture, 10-40 seconds"
            errorMessage={error ?? undefined}
            onRetry={() => void runVisualisation(true)}
          >
            {!loading && url && (
              beforeImageUrl ? (
                <div className="relative h-full w-full overflow-hidden bg-black/20">
                  <img
                    src={url}
                    alt={`AI visualisation (${kind})`}
                    className="h-full w-full object-contain"
                  />
                  <div
                    className="absolute inset-0 overflow-hidden pointer-events-none"
                    style={{ width: `${splitPct}%` }}
                  >
                    <img
                      src={beforeImageUrl}
                      alt={`Original ${kind} drawing`}
                      className="h-full w-full object-contain"
                    />
                  </div>
                  <div
                    aria-hidden="true"
                    className="absolute inset-y-0 w-0.5 bg-[var(--accent)] pointer-events-none"
                    style={{ left: `${splitPct}%` }}
                  />
                </div>
              ) : (
                <div className="h-full w-full overflow-hidden bg-black/20">
                  <img
                    src={url}
                    alt={`AI visualisation (${kind})`}
                    className="h-full w-full object-contain"
                  />
                </div>
              )
            )}
          </RefineFrame>
          {!loading && url && beforeImageUrl && (
            <label className="flex items-center gap-3 text-xs text-[var(--muted)]">
              <span>Drawing</span>
              <input
                type="range"
                min={0}
                max={100}
                value={splitPct}
                aria-label="Before and after comparison slider"
                onChange={(e) => setSplitPct(Number(e.target.value))}
                className="flex-1 accent-[var(--accent)]"
              />
              <span>AI render</span>
            </label>
          )}
        </div>
      )}
    </Card>
  );
};
