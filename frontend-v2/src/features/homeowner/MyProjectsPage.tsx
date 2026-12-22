import React, { useEffect, useState, useCallback, useMemo } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  PlusCircle,
  Search,
  LayoutGrid,
  List,
  RefreshCw,
  FolderKanban,
  ArrowUpDown,
} from 'lucide-react';
import { flexRender, type SortingState } from '@tanstack/react-table';
import {
  type LegacyColumnDef,
  getCoreRowModel,
  getSortedRowModel,
  useLegacyTable,
} from '@tanstack/react-table/legacy';
import {
  Button,
  Card,
  Badge,
  PageHeader,
  EmptyState,
  Skeleton,
  Modal,
  Input,
  Select,
} from '../../design-system';
import { apiService } from '../../services/apiService';
import { formatDimensionsFtIn } from '../../domain/units';
import { formatPKRShort } from '../../domain/currency';
import { ToastBar, ToastMessage } from '../shared/ToastBar';
import { ProjectCard } from './ProjectCard';
import {
  BackendProjectItem,
  getProjectId,
  getProjectTitle,
  getProjectPlanImage,
} from './projectHelpers';

export const MyProjectsPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [projects, setProjects] = useState<BackendProjectItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');
  const [search, setSearch] = useState(() => searchParams.get('q') || '');
  const [statusFilter, setStatusFilter] = useState('all');
  const [sortBy, setSortBy] = useState<'newest' | 'name'>('newest');

  const [deleteTarget, setDeleteTarget] = useState<BackendProjectItem | null>(null);
  const [deleteConfirmText, setDeleteConfirmText] = useState('');
  const [deleting, setDeleting] = useState(false);

  const [renameTarget, setRenameTarget] = useState<BackendProjectItem | null>(null);
  const [renameTitle, setRenameTitle] = useState('');
  const [renaming, setRenaming] = useState(false);

  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const pushToast = (kind: 'success' | 'error', text: string) =>
    setToasts((prev) => [...prev, { id: Date.now() + Math.random(), kind, text }]);

  const loadProjects = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiService.getProjects();
      setProjects(Array.isArray(data) ? data : []);
    } catch (e: any) {
      setError(e?.message || 'Failed to load projects.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let alive = true;
    apiService
      .getProjects()
      .then((data) => {
        if (alive) setProjects(Array.isArray(data) ? data : []);
      })
      .catch((e: any) => {
        if (alive) setError(e?.message || 'Failed to load projects.');
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await apiService.deleteProject(getProjectId(deleteTarget));
      setDeleteTarget(null);
      setDeleteConfirmText('');
      pushToast('success', 'Project deleted.');
      await loadProjects();
    } catch (e: any) {
      pushToast('error', e?.message || 'Delete failed.');
    } finally {
      setDeleting(false);
    }
  };

  const handleConfirmRename = async () => {
    if (!renameTarget || !renameTitle.trim()) return;
    setRenaming(true);
    try {
      await apiService.renameProject(getProjectId(renameTarget), renameTitle.trim());
      setRenameTarget(null);
      setRenameTitle('');
      pushToast('success', 'Project renamed.');
      await loadProjects();
    } catch (e: any) {
      pushToast('error', e?.message || 'Rename failed.');
    } finally {
      setRenaming(false);
    }
  };

  const [sorting, setSorting] = useState<SortingState>([]);

  const filtered = useMemo(
    () =>
      projects
        .filter((p) => {
          if (statusFilter !== 'all' && (p.status || '').toLowerCase() !== statusFilter.toLowerCase()) {
            return false;
          }
          if (search.trim()) {
            const q = search.toLowerCase();
            return (
              getProjectTitle(p).toLowerCase().includes(q) ||
              (p.prompt || '').toLowerCase().includes(q) ||
              getProjectId(p).toLowerCase().includes(q)
            );
          }
          return true;
        })
        .sort((a, b) => {
          if (sortBy === 'name') return getProjectTitle(a).localeCompare(getProjectTitle(b));
          const ta = new Date(a.updatedAt || a.createdAt || a.timestamp || 0).getTime();
          const tb = new Date(b.updatedAt || b.createdAt || b.timestamp || 0).getTime();
          return tb - ta;
        }),
    [projects, statusFilter, search, sortBy]
  );

  const columns = useMemo<LegacyColumnDef<BackendProjectItem>[]>(
    () => [
      {
        id: 'thumbnail',
        header: 'Preview',
        enableSorting: false,
        cell: ({ row }) => {
          const thumb = getProjectPlanImage(row.original);
          const title = getProjectTitle(row.original);
          return thumb ? (
            <img
              src={thumb}
              alt={title}
              className="h-10 w-14 rounded-[var(--radius-sm)] object-cover border border-[var(--border)] bg-[var(--surface-2)]"
            />
          ) : (
            <div className="h-10 w-14 rounded-[var(--radius-sm)] border border-[var(--border)] bg-[var(--surface-2)] flex items-center justify-center text-[10px] text-[var(--muted-2)]">
              2D
            </div>
          );
        },
      },
      {
        id: 'title',
        accessorFn: (row) => getProjectTitle(row),
        header: 'Project',
        cell: ({ row }) => (
          <span className="font-semibold text-[var(--ink)]">{getProjectTitle(row.original)}</span>
        ),
      },
      {
        id: 'plot',
        accessorFn: (row) => {
          const w = row.plot?.width_ft || row.plot_width_ft || 0;
          const l = row.plot?.length_ft || row.plot_length_ft || 0;
          return w * l;
        },
        header: 'Plot',
        cell: ({ row }) => {
          const w = row.original.plot?.width_ft || row.original.plot_width_ft;
          const l = row.original.plot?.length_ft || row.original.plot_length_ft;
          return (
            <span className="font-mono text-[var(--muted)]">
              {w && l ? formatDimensionsFtIn(w, l) : '—'}
            </span>
          );
        },
      },
      {
        id: 'status',
        accessorFn: (row) => row.status || 'Saved',
        header: 'Status',
        cell: ({ row }) => {
          const st = row.original.status;
          return (
            <Badge tone={st === 'PASS' ? 'success' : 'neutral'}>
              {st === 'PASS' ? 'Design ready' : st || 'Saved'}
            </Badge>
          );
        },
      },
      {
        id: 'cost',
        accessorFn: (row) => row.total_cost_pkr ?? row.design_cost?.summary?.grand_total_pkr ?? 0,
        header: 'Latest Cost',
        cell: ({ row }) => {
          const cost =
            row.original.total_cost_pkr ?? row.original.design_cost?.summary?.grand_total_pkr;
          return (
            <span className="font-mono tabular-nums text-[var(--ink)]">
              {cost ? formatPKRShort(cost) : '—'}
            </span>
          );
        },
      },
      {
        id: 'actions',
        header: () => <span className="block text-right">Actions</span>,
        enableSorting: false,
        cell: ({ row }) => {
          const p = row.original;
          const pid = getProjectId(p);
          const title = getProjectTitle(p);
          return (
            <div className="flex items-center justify-end gap-1.5">
              <Link to={`/app/homeowner/workspace/${encodeURIComponent(pid)}`}>
                <Button variant="ghost" size="sm">Open</Button>
              </Link>
              <Link to={`/app/homeowner/jobs?projectId=${encodeURIComponent(pid)}`}>
                <Button variant="secondary" size="sm">Post a job</Button>
              </Link>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => { setRenameTarget(p); setRenameTitle(title); }}
              >
                Rename
              </Button>
              <Button
                variant="ghost"
                size="sm"
                className="text-danger"
                onClick={() => { setDeleteTarget(p); setDeleteConfirmText(''); }}
              >
                Delete
              </Button>
            </div>
          );
        },
      },
    ],
    []
  );

  const table = useLegacyTable({
    data: filtered,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="My Projects"
        description="Manage saved architectural projects from backend storage."
        actions={
          <Link to="/app/homeowner/new-design">
            <Button variant="primary" leftIcon={<PlusCircle className="h-4 w-4" />}>
              New Design
            </Button>
          </Link>
        }
      />

      {/* Filters & Controls */}
      <Card padding="sm" className="flex flex-col md:flex-row items-stretch md:items-center justify-between gap-3">
        <div className="flex-1 flex flex-col sm:flex-row gap-2.5">
          <div className="relative flex-1">
            <Search className="h-4 w-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by project name, prompt or ID..."
              aria-label="Search projects"
              className="w-full pl-9 pr-3 py-2 text-xs bg-paper border border-line rounded-[6px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            />
          </div>
          <Select
            aria-label="Filter by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            options={[
              { value: 'all', label: 'All Statuses' },
              { value: 'PASS', label: 'Passed' },
              { value: 'completed', label: 'Completed' },
              { value: 'draft', label: 'Draft' },
            ]}
          />
          <Select
            aria-label="Sort projects"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as 'newest' | 'name')}
            options={[
              { value: 'newest', label: 'Newest First' },
              { value: 'name', label: 'Name (A–Z)' },
            ]}
          />
        </div>
        <div className="flex items-center gap-1 self-end md:self-auto bg-paper p-1 rounded-[6px] border border-line">
          <button
            type="button"
            onClick={() => setViewMode('grid')}
            aria-label="Grid view"
            className={`p-1.5 rounded cursor-pointer ${viewMode === 'grid' ? 'bg-surface text-ink-900 shadow-xs' : 'text-slate-500'}`}
          >
            <LayoutGrid className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => setViewMode('list')}
            aria-label="List view"
            className={`p-1.5 rounded cursor-pointer ${viewMode === 'list' ? 'bg-surface text-ink-900 shadow-xs' : 'text-slate-500'}`}
          >
            <List className="h-4 w-4" />
          </button>
        </div>
      </Card>

      {loading && (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <Card key={i} padding="md" className="space-y-3">
              <Skeleton className="h-36 w-full" />
              <Skeleton className="h-4 w-2/3" />
            </Card>
          ))}
        </div>
      )}

      {!loading && error && (
        <Card padding="lg" className="border-danger/40 bg-red-50/50 space-y-3">
          <p className="text-sm font-semibold text-danger">Failed to load projects</p>
          <p className="text-xs text-ink-700">{error}</p>
          <Button variant="secondary" size="sm" onClick={loadProjects} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
            Retry
          </Button>
        </Card>
      )}

      {!loading && !error && filtered.length === 0 && (
        <EmptyState
          icon={<FolderKanban className="h-5 w-5" />}
          title={projects.length === 0 ? 'No saved projects yet' : 'No projects match your filter'}
          description={
            projects.length === 0
              ? 'Create your first architectural design to save it here.'
              : 'Try clearing your search or status filter.'
          }
          action={
            <Link to="/app/homeowner/new-design">
              <Button variant="primary" size="sm">Create New Design</Button>
            </Link>
          }
        />
      )}

      {!loading && !error && filtered.length > 0 && viewMode === 'grid' && (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {filtered.map((p, idx) => (
            <ProjectCard
              key={getProjectId(p)}
              project={p}
              delayMs={idx * 45}
              onRename={(proj) => {
                setRenameTarget(proj);
                setRenameTitle(getProjectTitle(proj));
              }}
              onDelete={(proj) => {
                setDeleteTarget(proj);
                setDeleteConfirmText('');
              }}
            />
          ))}
        </div>
      )}

      {!loading && !error && filtered.length > 0 && viewMode === 'list' && (
        <Card padding="none" className="overflow-x-auto bg-[var(--surface-1)] border-[var(--border)]">
          <table className="w-full text-left text-xs">
            <thead className="bg-[var(--surface-2)] border-b border-[var(--border)] text-[var(--muted)]">
              {table.getHeaderGroups().map((headerGroup) => (
                <tr key={headerGroup.id}>
                  {headerGroup.headers.map((header) => (
                    <th key={header.id} className="px-4 py-3 font-semibold">
                      {header.isPlaceholder ? null : header.column.getCanSort() ? (
                        <button
                          type="button"
                          onClick={header.column.getToggleSortingHandler()}
                          className="inline-flex items-center gap-1 hover:text-[var(--ink)] transition-colors"
                        >
                          {flexRender(header.column.columnDef.header, header.getContext())}
                          <ArrowUpDown className="h-3 w-3 opacity-60" />
                        </button>
                      ) : (
                        flexRender(header.column.columnDef.header, header.getContext())
                      )}
                    </th>
                  ))}
                </tr>
              ))}
            </thead>
            <tbody className="divide-y divide-[var(--border)]">
              {table.getRowModel().rows.map((row) => (
                <tr key={row.id} className="hover:bg-[var(--surface-2)]/70 transition-colors">
                  {row.getVisibleCells().map((cell) => (
                    <td key={cell.id} className="px-4 py-3">
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {/* Rename Project Modal */}
      <Modal
        open={!!renameTarget}
        onClose={() => setRenameTarget(null)}
        title="Rename Project"
        description="Update the display title for this saved project."
        size="sm"
        footer={
          <>
            <Button variant="secondary" size="sm" onClick={() => setRenameTarget(null)} disabled={renaming}>
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={renaming}
              disabled={!renameTarget || !renameTitle.trim()}
              onClick={handleConfirmRename}
            >
              Save Name
            </Button>
          </>
        }
      >
        {renameTarget && (
          <Input
            label="Project title"
            value={renameTitle}
            onChange={(e) => setRenameTitle(e.target.value)}
            placeholder="e.g. DHA Phase 6 Residence"
          />
        )}
      </Modal>

      {/* Typed-Name Delete Confirmation Modal */}
      <Modal
        open={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        title="Confirm Project Deletion"
        description="This action permanently removes the project from saved_projects.json."
        size="sm"
        footer={
          <>
            <Button variant="secondary" size="sm" onClick={() => setDeleteTarget(null)} disabled={deleting}>
              Cancel
            </Button>
            <Button
              variant="danger"
              size="sm"
              loading={deleting}
              disabled={!deleteTarget || deleteConfirmText.trim() !== getProjectTitle(deleteTarget)}
              onClick={handleConfirmDelete}
            >
              Delete Permanently
            </Button>
          </>
        }
      >
        {deleteTarget && (
          <div className="space-y-3">
            <p className="text-xs text-ink-700">
              Type <strong className="font-mono text-ink-900">{getProjectTitle(deleteTarget)}</strong> to confirm:
            </p>
            <Input
              label="Project name"
              value={deleteConfirmText}
              onChange={(e) => setDeleteConfirmText(e.target.value)}
              placeholder={getProjectTitle(deleteTarget)}
            />
          </div>
        )}
      </Modal>
      <ToastBar toasts={toasts} onDismiss={(id) => setToasts((p) => p.filter((t) => t.id !== id))} />
    </div>
  );
};
