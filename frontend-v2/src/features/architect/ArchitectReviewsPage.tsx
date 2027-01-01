import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { FileCheck2, RefreshCw, ExternalLink, MessageSquare } from 'lucide-react';
import { Badge, Button, Card, EmptyState, PageHeader, Skeleton } from '../../design-system';
import { ReviewRequestsPanel } from './ReviewRequestsPanel';
import { communityApi } from '../../services/communityApi';
import { useAuth } from '../../auth/useAuth';
import { sqFtToMarla } from '../../domain/units';

function formatRelative(ts?: number | string | null): string {
  if (!ts) return 'No comments yet';
  const num = Number(ts);
  const ms = Number.isFinite(num) ? (num < 1e12 ? num * 1000 : num) : Date.parse(String(ts));
  if (!Number.isFinite(ms)) return '';
  const diff = Math.max(0, Math.floor((Date.now() - ms) / 1000));
  if (diff < 60) return 'just now';
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return new Date(ms).toLocaleDateString();
}

export const ArchitectReviewsPage: React.FC = () => {
  const { user } = useAuth();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reviewing, setReviewing] = useState<any[]>([]);
  const [filter, setFilter] = useState<'open' | 'all'>('all');

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await communityApi.getReviewsSummary();
      setReviewing(Array.isArray(res?.reviewing) ? res.reviewing : []);
    } catch (e: any) {
      setError(e?.message || 'Could not load design reviews.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const t = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(t);
  }, [load]);

  const sortedItems = useMemo(() => {
    const filtered =
      filter === 'open' ? reviewing.filter((r) => Number(r.open || 0) > 0) : reviewing;
    return [...filtered].sort((a, b) => {
      const awaitA = Number(a.open || 0) > 0 || (Number(a.open || 0) + Number(a.resolved || 0) === 0) ? 1 : 0;
      const awaitB = Number(b.open || 0) > 0 || (Number(b.open || 0) + Number(b.resolved || 0) === 0) ? 1 : 0;
      if (awaitB !== awaitA) return awaitB - awaitA;
      const la = Number(a.last_comment_at || 0);
      const lb = Number(b.last_comment_at || 0);
      if (lb !== la) return lb - la;
      return Number(b.shared_at || 0) - Number(a.shared_at || 0);
    });
  }, [reviewing, filter]);

  const listingsPath =
    user?.role === 'contractor' ? '/app/contractor/listings' : '/app/architect/listings';

  return (
    <div className="space-y-5 max-w-[1200px]">
      {user?.role === 'architect' && <ReviewRequestsPanel />}
      <PageHeader
        title="Client Designs"
        description="Designs homeowners sent you for review. Open one to pin comments on the plan; the homeowner is notified and can reply."
        actions={
          <div className="inline-flex rounded-[8px] border border-[var(--border)] bg-[var(--surface-1)] p-0.5 text-xs">
            <button
              type="button"
              onClick={() => setFilter('open')}
              className={`min-h-[44px] sm:min-h-0 px-3 py-1.5 rounded-[6px] font-medium cursor-pointer transition-colors ${
                filter === 'open'
                  ? 'bg-[var(--surface-2)] text-[var(--ink)] border border-[var(--border)]'
                  : 'text-[var(--muted)] hover:text-[var(--ink)]'
              }`}
            >
              Open ({reviewing.filter((r) => Number(r.open || 0) > 0).length})
            </button>
            <button
              type="button"
              onClick={() => setFilter('all')}
              className={`min-h-[44px] sm:min-h-0 px-3 py-1.5 rounded-[6px] font-medium cursor-pointer transition-colors ${
                filter === 'all'
                  ? 'bg-[var(--surface-2)] text-[var(--ink)] border border-[var(--border)]'
                  : 'text-[var(--muted)] hover:text-[var(--ink)]'
              }`}
            >
              All ({reviewing.length})
            </button>
          </div>
        }
      />

      {loading && (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <Card key={i} padding="md" className="space-y-3">
              <Skeleton className="aspect-[4/3] w-full" />
              <Skeleton className="h-4 w-2/3" />
            </Card>
          ))}
        </div>
      )}

      {!loading && error && (
        <Card padding="lg" className="border-danger/40 bg-red-500/10 space-y-3">
          <p className="text-xs text-danger">{error}</p>
          <Button variant="secondary" size="sm" onClick={load} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
            Retry
          </Button>
        </Card>
      )}

      {!loading && !error && sortedItems.length === 0 && (
        <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
          <EmptyState
            icon={<FileCheck2 className="h-5 w-5" />}
            title={filter === 'open' ? 'No open review threads' : 'No projects to review yet'}
            description={
              filter === 'open'
                ? 'All shared projects have their review threads resolved. Switch to All to inspect every shared plan.'
                : 'Homeowners share designs with you from your listing or by email. Once shared, they appear here.'
            }
            action={
              filter === 'open' ? (
                <Button variant="secondary" size="sm" onClick={() => setFilter('all')}>
                  Show all shared projects
                </Button>
              ) : (
                <Link to={listingsPath}>
                  <Button variant="primary" size="sm">Create your listing</Button>
                </Link>
              )
            }
          />
        </Card>
      )}

      {!loading && !error && sortedItems.length > 0 && (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {sortedItems.map((item) => {
            const proj = item.project || {};
            const thumb = proj.plan_image || proj.images?.ground || proj.thumbnail;
            const w = proj.plot?.width_ft;
            const l = proj.plot?.length_ft;
            const marla = proj.plot?.marla || (w && l ? `${sqFtToMarla(w * l).toFixed(1)} Marla` : '');
            const openCount = Number(item.open || 0);
            const resolvedCount = Number(item.resolved || 0);
            return (
              <Card key={item.project_id} padding="none" className="overflow-hidden bg-[var(--surface-1)] border-[var(--border)] flex flex-col justify-between">
                <div>
                  <div className="aspect-[4/3] bg-[var(--surface-2)] border-b border-[var(--border)] flex items-center justify-center overflow-hidden">
                    {thumb ? (
                      <img src={thumb} alt={proj.title || item.project_id} className="w-full h-full object-contain bg-white p-2" />
                    ) : (
                      <FileCheck2 className="h-8 w-8 text-[var(--muted)]" />
                    )}
                  </div>
                  <div className="p-4 space-y-1.5">
                    <div className="flex items-start justify-between gap-2">
                      <h2 className="text-sm font-bold text-[var(--ink)] line-clamp-1">
                        {proj.title || item.project_id}
                      </h2>
                      <Badge tone={openCount > 0 ? 'warning' : 'success'}>
                        {openCount > 0 ? `${openCount} open` : 'Caught up'}
                      </Badge>
                    </div>
                    {w && l && (
                      <p className="text-xs font-mono text-[var(--muted)] tabular-nums">
                        {w}&apos; × {l}&apos;{marla ? ` (${marla})` : ''}
                      </p>
                    )}
                    <p className="text-xs text-[var(--muted)]">
                      Owner: {item.owner?.name || 'Homeowner'}
                    </p>
                    <p className="text-[11px] text-[var(--muted)] flex items-center gap-1.5">
                      <MessageSquare className="h-3 w-3" />
                      <span>
                        {openCount} open · {resolvedCount} resolved · {formatRelative(item.last_comment_at)}
                      </span>
                    </p>
                  </div>
                </div>
                <div className="px-4 py-2.5 bg-[var(--surface-2)] border-t border-[var(--border)] flex justify-end">
                  <Link to={`/app/homeowner/workspace/${encodeURIComponent(item.project_id)}?tab=2d&comments=1`}>
                    <Button variant="primary" size="sm" rightIcon={<ExternalLink className="h-3.5 w-3.5" />}>
                      Open Review
                    </Button>
                  </Link>
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
};
