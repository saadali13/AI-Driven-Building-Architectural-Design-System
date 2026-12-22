import React, { useEffect, useState, useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
  PlusCircle,
  FolderKanban,
  CheckCircle2,
  Calculator,
  RefreshCw,
  ArrowRight,
  LayoutGrid,
  Play,
  Share2,
  Bookmark,
  Compass,
  Clock,
} from 'lucide-react';
import {
  Button,
  Card,
  Badge,
  PageHeader,
  StatCard,
  EmptyState,
  Skeleton,
  Modal,
  Input,
} from '../../design-system';
import { useAuth } from '../../auth/useAuth';
import { apiService } from '../../services/apiService';
import { formatPKRShort } from '../../domain/currency';
import { ToastBar, ToastMessage } from '../shared/ToastBar';
import { ProjectCard } from './ProjectCard';
import {
  BackendProjectItem,
  getProjectId,
  getProjectTitle,
  getLastProjectId,
  isDesignReady,
} from './projectHelpers';

const EMPTY_EXAMPLE_PROMPTS = [
  { label: '5 Marla Modern (25×45)', prompt: '5 marla house 25x45, 2 storey, 1 ground bedroom, 2 first floor bedrooms, kitchen, car porch' },
  { label: '10 Marla Family (35×65)', prompt: '10 marla house 35x65, 2 storey, 4 bedrooms, drawing room, TV lounge, kitchen, car porch, modern style' },
  { label: '5 Marla Roman Urdu', prompt: '5 marla ghar 25x45, 2 manzil, 2 kamray, kitchen, lounge, Lahore' },
];


export const HomeownerDashboardPage: React.FC = () => {
  const { user, designsToday, dailyLimit } = useAuth();
  const [projects, setProjects] = useState<BackendProjectItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [renameTarget, setRenameTarget] = useState<BackendProjectItem | null>(null);
  const [renameTitle, setRenameTitle] = useState('');
  const [renaming, setRenaming] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState<BackendProjectItem | null>(null);
  const [deleteConfirmText, setDeleteConfirmText] = useState('');
  const [deleting, setDeleting] = useState(false);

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
      setError(e?.message || 'Failed to load projects from backend.');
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
        if (alive) setError(e?.message || 'Failed to load projects from backend.');
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  const handleConfirmRename = async () => {
    if (!renameTarget || !renameTitle.trim()) return;
    setRenaming(true);
    try {
      await apiService.renameProject(getProjectId(renameTarget), renameTitle.trim());
      setRenameTarget(null);
      pushToast('success', 'Project renamed.');
      await loadProjects();
    } catch (e: any) {
      pushToast('error', e?.message || 'Rename failed.');
    } finally {
      setRenaming(false);
    }
  };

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

  const passCount = projects.filter(isDesignReady).length;
  const latestWithCost = projects.find((p) => (p.total_cost_pkr ?? p.design_cost?.summary?.grand_total_pkr));
  const latestCost = latestWithCost?.total_cost_pkr ?? latestWithCost?.design_cost?.summary?.grand_total_pkr;
  const lastId = getLastProjectId();
  const continueProject =
    projects.find((p) => getProjectId(p) === lastId) || projects[0];

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Welcome, ${user?.name || 'Homeowner'}`}
        description="Describe your plot, approve your Design Brief, and inspect synchronised 2D, 3D, elevation and PKR cost outputs."
        badge={<Badge tone="accent">Homeowner</Badge>}
        actions={
          <div className="flex flex-wrap gap-2">
            {continueProject && (
              <Link to={`/app/homeowner/workspace/${encodeURIComponent(getProjectId(continueProject))}`}>
                <Button variant="secondary" size="md" leftIcon={<Play className="h-3.5 w-3.5" />}>
                  Continue Last Project
                </Button>
              </Link>
            )}
            <Link to="/app/homeowner/new-design">
              <Button
                variant="primary"
                leftIcon={<PlusCircle className="h-4 w-4" />}
              >
                New design
              </Button>
            </Link>
          </div>
        }
      />

      {/* 4-Tile KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Designs made"
          value={loading ? '—' : projects.length}
          hint={`${passCount} design ready`}
          icon={<FolderKanban className="h-4 w-4" />}
        />
        <StatCard
          label="Saved"
          value={loading ? '—' : projects.length}
          hint="Synced with your account"
          icon={<Bookmark className="h-4 w-4" />}
        />
        <StatCard
          label="Shared"
          value={loading ? '—' : 0}
          hint="With architects or contractors"
          icon={<Share2 className="h-4 w-4" />}
        />
        <StatCard
          label="Estimated budget (PKR)"
          value={loading ? '—' : latestCost ? formatPKRShort(latestCost) : 'None yet'}
          hint={latestWithCost ? getProjectTitle(latestWithCost) : 'Generate a design to calculate'}
          icon={<Calculator className="h-4 w-4" />}
        />
      </div>

      {/* Onboarding Checklist */}
      {!loading && !error && (
        <Card padding="md" className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-ink-900">Your design checklist</h2>
              <p className="text-xs text-[var(--text-2)]">Three steps from plot brief to verified professional review.</p>
            </div>
            <span className="text-xs font-mono text-[var(--accent)] font-semibold">
              {[projects.length > 0, passCount > 0, false].filter(Boolean).length}/3
            </span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            <Link
              to="/app/homeowner/new-design"
              className="flex items-start gap-2.5 p-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] hover:border-[var(--accent)] transition-colors"
            >
              <CheckCircle2 className={`h-4 w-4 shrink-0 mt-0.5 ${projects.length > 0 ? 'text-[var(--accent)]' : 'text-[var(--muted)]'}`} />
              <div>
                <p className="font-semibold text-ink-900">1. Create a house brief</p>
                <p className="text-[var(--text-2)] mt-0.5">Plot size, society, and rooms in English or Roman Urdu.</p>
              </div>
            </Link>
            <Link
              to={continueProject ? `/app/homeowner/workspace/${encodeURIComponent(getProjectId(continueProject))}` : '/app/homeowner/cost'}
              className="flex items-start gap-2.5 p-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] hover:border-[var(--accent)] transition-colors"
            >
              <CheckCircle2 className={`h-4 w-4 shrink-0 mt-0.5 ${passCount > 0 ? 'text-[var(--accent)]' : 'text-[var(--muted)]'}`} />
              <div>
                <p className="font-semibold text-ink-900">2. Inspect 2D, 3D & PKR BOQ</p>
                <p className="text-[var(--text-2)] mt-0.5">Check setbacks, elevation, and estimated cost.</p>
              </div>
            </Link>
            <Link
              to="/app/homeowner/marketplace"
              className="flex items-start gap-2.5 p-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] hover:border-[var(--accent)] transition-colors"
            >
              <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5 text-[var(--muted)]" />
              <div>
                <p className="font-semibold text-ink-900">3. Hire a verified pro</p>
                <p className="text-[var(--text-2)] mt-0.5">Share with a PCATP architect or PEC contractor.</p>
              </div>
            </Link>
          </div>
        </Card>
      )}

      {/* Loading */}
      {loading && (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <Card key={i} padding="md" className="space-y-3">
              <Skeleton className="aspect-[4/3] w-full" />
              <Skeleton className="h-4 w-2/3" />
              <Skeleton className="h-3 w-1/2" />
            </Card>
          ))}
        </div>
      )}

      {/* Error */}
      {!loading && error && (
        <Card padding="lg" className="border-danger/40 bg-red-50/50 space-y-3">
          <p className="text-sm font-semibold text-danger">Could not load projects</p>
          <p className="text-xs text-ink-700">{error}</p>
          <Button variant="secondary" size="sm" onClick={loadProjects} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
            Retry
          </Button>
        </Card>
      )}

      {/* Empty State with 3 Example Prompts */}
      {!loading && !error && projects.length === 0 && (
        <EmptyState
          variant="house"
          icon={<FolderKanban className="h-5 w-5" />}
          title="No saved projects yet"
          description="Pick an example prompt below to start your first design in seconds:"
          action={
            <div className="flex flex-wrap justify-center gap-2">
              {EMPTY_EXAMPLE_PROMPTS.map((ex) => (
                <Link key={ex.label} to={`/app/homeowner/new-design?prompt=${encodeURIComponent(ex.prompt)}`}>
                  <Button variant="secondary" size="sm">{ex.label}</Button>
                </Link>
              ))}
            </div>
          }
        />
      )}

      {/* Main + Side Columns */}
      {!loading && !error && projects.length > 0 && (
        <div className="grid lg:grid-cols-12 gap-5 items-start">
          <div className="lg:col-span-8 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-ink-900">Recent Projects</h2>
              <Link to="/app/homeowner/projects" className="text-xs font-semibold text-[var(--primary)] hover:underline inline-flex items-center gap-1">
                View all ({projects.length}) <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
            <div className="grid sm:grid-cols-2 gap-4">
              {projects.slice(0, 6).map((p, idx) => (
                <div key={getProjectId(p)} className="space-y-1.5">
                  <ProjectCard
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
                  <div className="grid grid-cols-4 gap-1">
                    {[
                      { label: '2D', tab: '2d' },
                      { label: '3D', tab: '3d' },
                      { label: 'Elev', tab: 'elevation' },
                      { label: 'Cost', tab: 'cost' },
                    ].map((q) => (
                      <Link
                        key={q.tab}
                        to={`/app/homeowner/workspace/${encodeURIComponent(getProjectId(p))}?tab=${q.tab}`}
                        className="text-center py-1.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] hover:bg-[var(--surface-2)] text-[11px] font-medium text-[var(--ink)] transition-colors"
                      >
                        {q.label}
                      </Link>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <aside className="lg:col-span-4 space-y-4">
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)] space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-[var(--ink)]">Quota left today</span>
                <span className="text-xs font-mono text-[var(--accent)]">
                  {typeof designsToday === 'number' && typeof dailyLimit === 'number'
                    ? `${Math.max(0, dailyLimit - designsToday)}/${dailyLimit}`
                    : '20/20'}
                </span>
              </div>
              <p className="text-xs text-[var(--muted)]">
                Each new generation uses 1 daily slot.
              </p>
            </Card>

            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)] space-y-3">
              <div className="flex items-center gap-2">
                <Compass className="h-4 w-4 text-[var(--accent)]" />
                <h3 className="text-xs font-bold text-[var(--ink)]">Find an architect</h3>
              </div>
              <p className="text-xs text-[var(--muted)]">
                Share a checked plan with a verified PCATP architect or PEC contractor for sign-off and pricing.
              </p>
              <Link to="/app/homeowner/marketplace" className="block">
                <Button variant="secondary" size="sm" className="w-full">
                  Browse Marketplace
                </Button>
              </Link>
            </Card>

            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)] space-y-2.5">
              <div className="flex items-center gap-2">
                <Clock className="h-4 w-4 text-[var(--muted)]" />
                <h3 className="text-xs font-bold text-[var(--ink)]">Recent activity</h3>
              </div>
              <ul className="space-y-2 text-xs text-[var(--muted)]">
                {projects.slice(0, 3).map((p) => (
                  <li key={getProjectId(p)} className="flex items-center justify-between gap-2">
                    <span className="truncate text-[var(--ink)]">{getProjectTitle(p)}</span>
                    <span className="text-[11px] font-mono shrink-0">{p.status || 'Saved'}</span>
                  </li>
                ))}
              </ul>
            </Card>
          </aside>
        </div>
      )}

      <Modal
        open={!!renameTarget}
        onClose={() => setRenameTarget(null)}
        title="Rename Project"
        size="sm"
        footer={
          <>
            <Button variant="secondary" size="sm" onClick={() => setRenameTarget(null)} disabled={renaming}>
              Cancel
            </Button>
            <Button variant="primary" size="sm" loading={renaming} disabled={!renameTitle.trim()} onClick={handleConfirmRename}>
              Save Name
            </Button>
          </>
        }
      >
        <Input label="Project title" value={renameTitle} onChange={(e) => setRenameTitle(e.target.value)} />
      </Modal>

      <Modal
        open={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        title="Delete Project"
        description="This permanently deletes the project from backend storage."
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
              Delete Project
            </Button>
          </>
        }
      >
        {deleteTarget && (
          <div className="space-y-3">
            <p className="text-xs text-ink-700 leading-relaxed">
              Type <strong className="font-mono text-ink-900">{getProjectTitle(deleteTarget)}</strong> below to confirm deletion.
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
