import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { History, ArrowRight, RefreshCw, Columns2 } from 'lucide-react';
import { ReactCompareSlider, ReactCompareSliderImage } from 'react-compare-slider';
import { Button, Card, Badge, EmptyState, Modal, PageHeader, Skeleton } from '../../design-system';
import { apiService } from '../../services/apiService';
import {
  BackendProjectItem,
  getProjectId,
  getProjectTitle,
  getProjectPlanImage,
  getProject3DImage,
  toDate,
} from './projectHelpers';

const SOURCE_LABELS: Record<string, string> = {
  generate: 'Original',
  edit_in_place: 'Edited',
  fix_error: 'Error fixed',
  site_choice: 'Your choice applied',
  alternative: 'New layout',
  regenerate_variant: 'New layout',
  refine_requirements: 'Requirements refined',
  redesign_with_change: 'Edited',
  front_change: 'Front changed',
};

interface ProjectWithVersions {
  project: BackendProjectItem;
  versions: Array<{
    version: number;
    source?: string;
    summary?: string;
    created_at?: string;
  }>;
}

export const DesignHistoryPage: React.FC = () => {
  const [entries, setEntries] = useState<ProjectWithVersions[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [compareEntry, setCompareEntry] = useState<ProjectWithVersions | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list: BackendProjectItem[] = await apiService.getProjects();
      const projects = Array.isArray(list) ? list : [];
      const resolved = await Promise.all(
        projects.map(async (p) => {
          const pid = getProjectId(p);
          try {
            const vRes = await apiService.getProjectVersions(pid);
            const versions = Array.isArray(vRes) && vRes.length > 0 ? vRes : [{ version: p.version || 1, source: 'generate' }];
            return { project: p, versions };
          } catch {
            return { project: p, versions: [{ version: p.version || 1, source: 'generate' }] };
          }
        })
      );
      setEntries(resolved);
    } catch (e: any) {
      setError(e?.message || 'Failed to load design history.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let alive = true;
    apiService
      .getProjects()
      .then(async (list: BackendProjectItem[]) => {
        const projects = Array.isArray(list) ? list : [];
        const resolved = await Promise.all(
          projects.map(async (p) => {
            const pid = getProjectId(p);
            try {
              const vRes = await apiService.getProjectVersions(pid);
              const versions =
                Array.isArray(vRes) && vRes.length > 0
                  ? vRes
                  : [{ version: p.version || 1, source: 'generate' }];
              return { project: p, versions };
            } catch {
              return { project: p, versions: [{ version: p.version || 1, source: 'generate' }] };
            }
          })
        );
        if (alive) setEntries(resolved);
      })
      .catch((e: any) => {
        if (alive) setError(e?.message || 'Failed to load design history.');
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Design History"
        description="Timeline of every generated and edited version across your saved projects."
        actions={
          <Button variant="secondary" size="sm" onClick={load} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
            Refresh
          </Button>
        }
      />

      {loading && (
        <div className="space-y-4">
          {[1, 2].map((i) => (
            <Card key={i} padding="lg" className="space-y-3">
              <Skeleton className="h-5 w-48" />
              <Skeleton className="h-16 w-full" />
            </Card>
          ))}
        </div>
      )}

      {!loading && error && (
        <Card padding="lg" className="border-danger/40 bg-red-50/50 space-y-3">
          <p className="text-xs text-danger">{error}</p>
          <Button variant="secondary" size="sm" onClick={load}>Retry</Button>
        </Card>
      )}

      {!loading && !error && entries.length === 0 && (
        <EmptyState
          icon={<History className="h-5 w-5" />}
          title="No version history yet"
          description="Generate a design first to track its versions here."
          action={
            <Link to="/app/homeowner/new-design">
              <Button variant="primary" size="sm">Create New Design</Button>
            </Link>
          }
        />
      )}

      {!loading && !error && entries.length > 0 && (
        <div className="space-y-5">
          {entries.map(({ project, versions }) => {
            const pid = getProjectId(project);
            const title = getProjectTitle(project);
            const thumb = getProject3DImage(project) || getProjectPlanImage(project);
            return (
              <Card key={pid} padding="lg" className="space-y-4 bg-white">
                <div className="flex items-center justify-between gap-3 border-b border-[var(--border)] pb-3">
                  <div className="flex items-center gap-3 min-w-0">
                    {thumb && (
                      <div className="h-12 w-16 rounded-[6px] border border-[var(--border)] overflow-hidden shrink-0 bg-[#FAF8F5]">
                        <img src={thumb} alt={title} className="w-full h-full object-cover" />
                      </div>
                    )}
                    <div className="min-w-0">
                      <h2 className="text-sm font-bold text-ink-900 truncate">{title}</h2>
                      <p className="text-[11px] font-mono text-[var(--text-2)]">{versions.length} version(s)</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {versions.length >= 2 && thumb && (
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => setCompareEntry({ project, versions })}
                        leftIcon={<Columns2 className="h-3.5 w-3.5" />}
                      >
                        Compare
                      </Button>
                    )}
                    <Link to={`/app/homeowner/workspace/${encodeURIComponent(pid)}`}>
                      <Button variant="secondary" size="sm">Open Latest</Button>
                    </Link>
                  </div>
                </div>

                <ol className="relative border-l-2 border-[var(--border)] ml-3 pl-5 space-y-3">
                  {[...versions].reverse().map((v) => {
                    const label = SOURCE_LABELS[v.source || 'generate'] || 'Updated';
                    const dateStr = toDate(v.created_at)?.toLocaleString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) || '';
                    return (
                      <li key={`${pid}-v${v.version}`} className="relative flex flex-col sm:flex-row sm:items-center justify-between gap-2 py-1">
                        <span
                          aria-hidden="true"
                          className="absolute -left-[27px] top-2 h-3 w-3 rounded-full bg-[var(--primary)] border-2 border-white"
                        />
                        <div className="space-y-0.5">
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-xs font-bold text-ink-900">v{v.version}</span>
                            <Badge tone="neutral">{label}</Badge>
                            {dateStr && <span className="text-[11px] text-[var(--text-2)]">{dateStr}</span>}
                          </div>
                          {v.summary && <p className="text-xs text-[var(--text-2)]">{v.summary}</p>}
                        </div>
                        <Link
                          to={`/app/homeowner/workspace/${encodeURIComponent(pid)}?version=${v.version}`}
                          className="text-xs font-semibold text-[var(--primary)] hover:underline inline-flex items-center gap-1 shrink-0"
                        >
                          Open this version <ArrowRight className="h-3 w-3" />
                        </Link>
                      </li>
                    );
                  })}
                </ol>
              </Card>
            );
          })}
        </div>
      )}

      <Modal
        open={Boolean(compareEntry)}
        onClose={() => setCompareEntry(null)}
        title={compareEntry ? `Compare versions — ${getProjectTitle(compareEntry.project)}` : 'Compare versions'}
        size="lg"
      >
        {compareEntry && (() => {
          const planImg = getProjectPlanImage(compareEntry.project);
          const renderImg = getProject3DImage(compareEntry.project) || planImg;
          const vOld = compareEntry.versions[0];
          const vNew = compareEntry.versions[compareEntry.versions.length - 1];
          return (
            <div className="space-y-4">
              <div className="flex items-center justify-between text-xs text-[var(--text-2)]">
                <span>Left: v{vOld?.version} ({SOURCE_LABELS[vOld?.source || 'generate'] || 'Earlier'})</span>
                <span>Right: v{vNew?.version} ({SOURCE_LABELS[vNew?.source || 'generate'] || 'Latest'})</span>
              </div>
              {planImg && renderImg ? (
                <div className="paper-card rounded-[10px] overflow-hidden border border-[var(--border)]">
                  <ReactCompareSlider
                    itemOne={<ReactCompareSliderImage src={planImg} alt={`Version ${vOld?.version}`} />}
                    itemTwo={<ReactCompareSliderImage src={renderImg} alt={`Version ${vNew?.version}`} />}
                    className="max-h-[460px]"
                  />
                </div>
              ) : (
                <p className="text-xs text-[var(--text-2)]">No preview images available for side-by-side comparison.</p>
              )}
            </div>
          );
        })()}
      </Modal>
    </div>
  );
};
