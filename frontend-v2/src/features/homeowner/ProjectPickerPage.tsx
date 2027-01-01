import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { FolderKanban, PlusCircle, RefreshCw, Search } from 'lucide-react';
import { Button, Card, EmptyState, Input, PageHeader, Select, Skeleton } from '../../design-system';
import { apiService } from '../../services/apiService';
import { WorkspaceTabId } from '../workspace/DesignWorkspacePage';
import { ProjectCard } from '../homeowner/ProjectCard';
import {
  BackendProjectItem,
  getLastProjectId,
  getProjectId,
  getProjectTitle,
} from '../homeowner/projectHelpers';

const TAB_TITLES: Record<WorkspaceTabId, string> = {
  '2d': '2D Floor Plan',
  '3d': '3D House Viewer',
  elevation: 'Front Elevation',
  cost: 'Cost Estimation',
  assistant: 'AI Design Assistant',
  rag: 'How This Design Was Made',
};

interface ProjectPickerPageProps {
  initialTab: WorkspaceTabId;
  sharedMode?: boolean;
}

export const ProjectPickerPage: React.FC<ProjectPickerPageProps> = ({
  initialTab,
  sharedMode = false,
}) => {
  const [projects, setProjects] = useState<BackendProjectItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState('');
  const [sortBy, setSortBy] = useState<'recent' | 'name'>('recent');

  const fetchList = useCallback(async () => {
    if (sharedMode) {
      const shares = await apiService.getSharesWithMe();
      const list = Array.isArray(shares) ? shares : [];
      return list.map((s: any) => ({
        ...(s.project || {}),
        project_id: s.project_id || s.project?.project_id || s.project?.id || '',
        id: s.project_id || s.project?.id || '',
        title: s.project_title || s.project?.title || s.project?.name || s.project_id,
        style: s.owner?.name || s.owner_name ? `Shared by ${s.owner?.name || s.owner_name}` : s.project?.style,
        updated_at: s.updated_at || s.created_at || s.project?.updated_at,
        read_only: true,
      })) as BackendProjectItem[];
    }
    const data = await apiService.getProjects();
    return Array.isArray(data) ? data : [];
  }, [sharedMode]);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await fetchList();
      setProjects(list);
    } catch (e: any) {
      setError(e?.message || 'Could not load projects.');
    } finally {
      setLoading(false);
    }
  }, [fetchList]);

  useEffect(() => {
    let alive = true;
    fetchList()
      .then((list) => {
        if (alive) setProjects(list);
      })
      .catch((e: any) => {
        if (alive) setError(e?.message || 'Could not load projects.');
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [fetchList]);

  const lastId = !sharedMode ? getLastProjectId() : '';

  const visibleProjects = useMemo(() => {
    const q = query.trim().toLowerCase();
    const filtered = projects.filter((p) => {
      if (!q) return true;
      const title = getProjectTitle(p).toLowerCase();
      const style = String(p.style || '').toLowerCase();
      const pid = getProjectId(p).toLowerCase();
      return title.includes(q) || style.includes(q) || pid.includes(q);
    });

    const sorted = [...filtered].sort((a, b) => {
      const idA = getProjectId(a);
      const idB = getProjectId(b);
      if (lastId) {
        if (idA === lastId && idB !== lastId) return -1;
        if (idB === lastId && idA !== lastId) return 1;
      }
      if (sortBy === 'name') {
        return getProjectTitle(a).localeCompare(getProjectTitle(b));
      }
      const dateA = new Date(a.updated_at || a.updatedAt || a.created_at || a.createdAt || 0).getTime();
      const dateB = new Date(b.updated_at || b.updatedAt || b.created_at || b.createdAt || 0).getTime();
      return (Number.isFinite(dateB) ? dateB : 0) - (Number.isFinite(dateA) ? dateA : 0);
    });

    return sorted;
  }, [projects, query, sortBy, lastId]);

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Choose a project — ${TAB_TITLES[initialTab]}`}
        description={
          sharedMode
            ? 'Select a project shared with you to inspect it in read-only mode.'
            : 'Select one of your saved projects to open it in this tool, or create a new design.'
        }
        actions={
          !sharedMode ? (
            <Link to="/app/homeowner/new-design">
              <Button variant="primary" leftIcon={<PlusCircle className="h-4 w-4" />}>
                Create New Design
              </Button>
            </Link>
          ) : undefined
        }
      />

      {!loading && !error && projects.length > 0 && (
        <div className="flex flex-col sm:flex-row sm:items-center gap-3">
          <div className="flex-1 max-w-md relative">
            <Search className="h-4 w-4 text-[var(--text-2)] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
            <Input
              aria-label="Search projects"
              placeholder="Search by project name, style, or ID…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="pl-9"
            />
          </div>
          <div className="w-full sm:w-48">
            <Select
              aria-label="Sort projects"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as 'recent' | 'name')}
              options={[
                { value: 'recent', label: 'Sort: Most recent' },
                { value: 'name', label: 'Sort: Name (A–Z)' },
              ]}
            />
          </div>
        </div>
      )}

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
        <Card padding="lg" className="border-danger/40 bg-red-50/50 space-y-3">
          <p className="text-xs text-danger">{error}</p>
          <Button variant="secondary" size="sm" onClick={load} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
            Retry
          </Button>
        </Card>
      )}

      {!loading && !error && projects.length === 0 && (
        <EmptyState
          icon={<FolderKanban className="h-5 w-5" />}
          title={sharedMode ? 'No client designs yet' : 'No projects yet'}
          description={
            sharedMode
              ? 'When a homeowner shares a project with you, it will appear here for read-only inspection.'
              : 'Create your first architectural design to open it in the 2D/3D workspace.'
          }
          action={
            !sharedMode ? (
              <Link to="/app/homeowner/new-design">
                <Button variant="primary" size="sm">Create your first design</Button>
              </Link>
            ) : undefined
          }
        />
      )}

      {!loading && !error && projects.length > 0 && visibleProjects.length === 0 && (
        <EmptyState
          icon={<Search className="h-5 w-5" />}
          title="No matching projects"
          description={`No projects match "${query}".`}
          action={
            <Button variant="secondary" size="sm" onClick={() => setQuery('')}>
              Clear search
            </Button>
          }
        />
      )}

      {!loading && !error && visibleProjects.length > 0 && (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {visibleProjects.map((p, idx) => {
            const pid = getProjectId(p);
            const isLast = Boolean(lastId && pid === lastId);
            return (
              <ProjectCard
                key={pid}
                project={p}
                delayMs={idx * 45}
                pinnedBadge={isLast ? 'Continue' : undefined}
                openTo={`/app/homeowner/workspace/${encodeURIComponent(pid)}?tab=${initialTab}`}
              />
            );
          })}
        </div>
      )}
    </div>
  );
};
