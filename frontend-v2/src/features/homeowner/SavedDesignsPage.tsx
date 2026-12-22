import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bookmark, PlusCircle, RefreshCw } from 'lucide-react';
import {
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  PageHeader,
  Select,
  Skeleton,
} from '../../design-system';
import { apiService } from '../../services/apiService';
import { ToastBar, ToastMessage } from '../shared/ToastBar';
import { ProjectCard } from './ProjectCard';
import {
  BackendProjectItem,
  getProjectId,
  getProjectTitle,
  isDesignReady,
} from './projectHelpers';

export const SavedDesignsPage: React.FC = () => {
  const [projects, setProjects] = useState<BackendProjectItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [plotFilter, setPlotFilter] = useState('all');
  const [styleFilter, setStyleFilter] = useState('all');

  const [renameTarget, setRenameTarget] = useState<BackendProjectItem | null>(null);
  const [renameTitle, setRenameTitle] = useState('');
  const [renaming, setRenaming] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState<BackendProjectItem | null>(null);
  const [deleteConfirmText, setDeleteConfirmText] = useState('');
  const [deleting, setDeleting] = useState(false);

  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const pushToast = (kind: 'success' | 'error', text: string) =>
    setToasts((prev) => [...prev, { id: Date.now() + Math.random(), kind, text }]);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiService.getProjects();
      setProjects((Array.isArray(data) ? data : []).filter(isDesignReady));
    } catch (e: any) {
      setError(e?.message || 'Failed to load saved designs.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let alive = true;
    apiService
      .getProjects()
      .then((data) => {
        if (alive) setProjects((Array.isArray(data) ? data : []).filter(isDesignReady));
      })
      .catch((e: any) => {
        if (alive) setError(e?.message || 'Failed to load saved designs.');
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  const styles = useMemo(
    () => Array.from(new Set(projects.map((p) => p.style).filter(Boolean) as string[])),
    [projects]
  );

  const filtered = projects.filter((p) => {
    const w = p.plot?.width_ft || p.plot_width_ft;
    if (plotFilter !== 'all') {
      if (plotFilter === '5_marla' && w !== 25) return false;
      if (plotFilter === '7_marla' && w !== 30) return false;
      if (plotFilter === '10_marla' && w !== 35) return false;
      if (plotFilter === '1_kanal' && w !== 50) return false;
    }
    if (styleFilter !== 'all' && p.style !== styleFilter) return false;
    return true;
  });

  const handleConfirmRename = async () => {
    if (!renameTarget || !renameTitle.trim()) return;
    setRenaming(true);
    try {
      await apiService.renameProject(getProjectId(renameTarget), renameTitle.trim());
      setRenameTarget(null);
      pushToast('success', 'Project renamed.');
      await load();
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
      await load();
    } catch (e: any) {
      pushToast('error', e?.message || 'Delete failed.');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Saved Designs"
        description="Completed, rule-checked designs ready for inspection, export, or editing."
        actions={
          <Link to="/app/homeowner/new-design">
            <Button variant="primary" leftIcon={<PlusCircle className="h-4 w-4" />}>
              New Design
            </Button>
          </Link>
        }
      />

      <Card padding="sm" className="flex flex-wrap items-center gap-3">
        <Select
          label="Plot size"
          value={plotFilter}
          onChange={(e) => setPlotFilter(e.target.value)}
          options={[
            { value: 'all', label: 'All Plot Sizes' },
            { value: '5_marla', label: '5 Marla (25 ft)' },
            { value: '7_marla', label: '7 Marla (30 ft)' },
            { value: '10_marla', label: '10 Marla (35 ft)' },
            { value: '1_kanal', label: '1 Kanal (50 ft)' },
          ]}
        />
        <Select
          label="Style"
          value={styleFilter}
          onChange={(e) => setStyleFilter(e.target.value)}
          options={[
            { value: 'all', label: 'All Styles' },
            ...styles.map((s) => ({ value: s, label: s })),
          ]}
        />
      </Card>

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

      {!loading && !error && filtered.length === 0 && (
        <EmptyState
          icon={<Bookmark className="h-5 w-5" />}
          title={projects.length === 0 ? 'No ready designs yet' : 'No designs match your filter'}
          description={
            projects.length === 0
              ? 'Generate a design to see completed plans here.'
              : 'Try clearing the plot size or style filter.'
          }
          action={
            <Link to="/app/homeowner/new-design">
              <Button variant="primary" size="sm">Create New Design</Button>
            </Link>
          }
        />
      )}

      {!loading && !error && filtered.length > 0 && (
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
        title="Confirm Project Deletion"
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
            />
          </div>
        )}
      </Modal>

      <ToastBar toasts={toasts} onDismiss={(id) => setToasts((p) => p.filter((t) => t.id !== id))} />
    </div>
  );
};
