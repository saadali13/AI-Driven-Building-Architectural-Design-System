import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Copy, ExternalLink, Eye, EyeOff, Flag, RefreshCw, RotateCcw } from 'lucide-react';
import { Button, Tabs, Toast } from '../../../design-system';
import { adminApi, type AdminJobItem, type AdminProjectItem, type QualityWatchItem } from '../adminApi';
import { useAdminQuery, useUrlQueryState } from '../useAdminQuery';
import { RequireScope } from '../scopes';
import { hasScope, useAdminScopes } from '../scopeUtils';
import { AdminPageHeader } from '../components/AdminPageHeader';
import { AdminStateGate } from '../components/NotEnabledState';
import { DataTable, type DataTableColumn } from '../components/DataTable';
import { FilterBar } from '../components/FilterBar';
import { StatusBadge } from '../components/StatusBadge';
import { ConfirmActionModal } from '../components/ConfirmActionModal';
import { formatDuration, formatKarachiTime, formatRelativeTime, maskEmail } from '../components/formatters';
import { formatJobKind, proWorkApi } from '../../../services/proWorkApi';
import { formatLabel } from '../../../utils/labels';

const DEFAULT_FILTERS = {
  tab: 'projects',
  q: '',
  status: '',
  deleted: '',
  reported: '',
  sort: '',
  page: '1',
};

const AdminProjectsContent: React.FC = () => {
  const scopes = useAdminScopes();
  const canModerate = hasScope(scopes, 'moderator');

  const { values, setValues, resetAll } = useUrlQueryState(DEFAULT_FILTERS);
  const pageNum = Math.max(1, Number(values.page) || 1);
  const pageSize = 25;

  const [autoRefresh, setAutoRefresh] = useState(true);
  const [expandedJobId, setExpandedJobId] = useState<string | null>(null);
  const [modal, setModal] = useState<
    | { type: 'view'; project: AdminProjectItem }
    | { type: 'hide'; project: AdminProjectItem }
    | { type: 'restore'; project: AdminProjectItem }
    | { type: 'reportWatch'; item: QualityWatchItem }
    | null
  >(null);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const projectsQuery = useAdminQuery(
    () =>
      adminApi.getProjects({
        q: values.q,
        status: values.status,
        deleted: values.deleted,
        reported: values.reported,
        sort: values.sort,
        page: pageNum,
        page_size: pageSize,
      }),
    '/api/admin/projects',
    [values.tab, values.q, values.status, values.deleted, values.reported, values.sort, pageNum]
  );

  const jobsQuery = useAdminQuery(
    () => adminApi.getJobs({ status: values.status, q: values.q, page: pageNum, page_size: pageSize }),
    '/api/admin/jobs',
    [values.tab, values.status, values.q, pageNum]
  );

  const watchQuery = useAdminQuery(
    () => adminApi.getQualityWatch({ page: pageNum, page_size: pageSize }),
    '/api/admin/quality-watch',
    [values.tab, pageNum]
  );

  const proJobsQuery = useAdminQuery(
    async () => {
      const res = await proWorkApi.listJobs();
      const all = Array.isArray(res?.items) ? res.items : [];
      const q = values.q.trim().toLowerCase();
      const filtered = q
        ? all.filter(
            (j: any) =>
              String(j.title || '').toLowerCase().includes(q) ||
              String(j.owner_name || '').toLowerCase().includes(q) ||
              String(j.city || '').toLowerCase().includes(q)
          )
        : all;
      return { items: filtered, total: filtered.length, page: 1, page_size: Math.max(25, filtered.length) };
    },
    '/api/pro/jobs',
    [values.tab, values.q]
  );

  const proJobCols: DataTableColumn<any>[] = [
    {
      key: 'title',
      header: 'Job',
      render: (j) => (
        <div className="space-y-0.5">
          <span className="font-semibold text-ink-900 block">{j.title || 'Untitled job'}</span>
          <span className="text-[11px] text-[var(--text-2)]">
            {[j.city, j.plot_size].filter(Boolean).join(' · ') || '—'}
          </span>
        </div>
      ),
    },
    {
      key: 'owner_name',
      header: 'Homeowner',
      render: (j) => <span className="text-xs">{j.owner_name || 'Homeowner'}</span>,
    },
    {
      key: 'kind',
      header: 'Type',
      render: (j) => <span className="text-xs">{formatJobKind(j.kind)}</span>,
    },
    {
      key: 'budget',
      header: 'Budget',
      render: (j) => {
        const min = Number(j.budget_min || 0);
        const max = Number(j.budget_max || 0);
        if (!min && !max) return <span className="text-xs text-[var(--text-2)]">—</span>;
        return (
          <span className="text-xs font-mono">
            {min ? `Rs ${min.toLocaleString('en-PK')}` : '—'}
            {max ? ` – Rs ${max.toLocaleString('en-PK')}` : ''}
          </span>
        );
      },
    },
    {
      key: 'bids_count',
      header: 'Bids',
      render: (j) => <span className="text-xs font-semibold">{Number(j.bids_count || 0)}</span>,
    },
    {
      key: 'status',
      header: 'Status',
      render: (j) => <StatusBadge status={formatLabel(j.status, 'Open')} />,
    },
    {
      key: 'created_at',
      header: 'Posted',
      render: (j) => <span className="text-xs text-[var(--text-2)]">{formatRelativeTime(j.created_at)}</span>,
    },
  ];

  useEffect(() => {
    if (values.tab !== 'jobs' || !autoRefresh) return;
    const timer = window.setInterval(() => {
      if (typeof document !== 'undefined' && document.hidden) return;
      void jobsQuery.refetch();
    }, 10_000);
    return () => window.clearInterval(timer);
  }, [values.tab, autoRefresh, jobsQuery]);

  const projectCols: DataTableColumn<AdminProjectItem>[] = [
    {
      key: 'title',
      header: 'Project',
      sortable: true,
      exportValue: (p) => p.title || p.root_id,
      render: (p) => (
        <div className="space-y-0.5">
          <div className="flex items-center gap-1.5">
            <span className="font-semibold text-ink-900">{p.title || p.root_id}</span>
            {p.deleted && <StatusBadge status="Hidden" />}
          </div>
          <p className="text-[11px] font-mono text-[var(--text-2)]">
            {p.plot || '—'} · {p.style || '—'}
          </p>
        </div>
      ),
    },
    {
      key: 'owner',
      header: 'Owner',
      exportValue: (p) => p.owner?.email_masked || maskEmail(p.owner?.email),
      render: (p) => (
        <span className="font-mono text-xs text-[var(--text-2)]">
          {p.owner?.email_masked || maskEmail(p.owner?.email)}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      sortable: true,
      exportValue: (p) => p.status,
      render: (p) => <StatusBadge status={p.status} />,
    },
    {
      key: 'versions',
      header: 'Versions',
      align: 'right',
      exportValue: (p) => p.versions,
      render: (p) => <span className="font-mono text-xs">v{p.latest_version} ({p.versions})</span>,
    },
    {
      key: 'reports_count',
      header: 'Reports',
      align: 'right',
      exportValue: (p) => p.reports_count ?? 0,
      render: (p) => <span className="font-mono text-xs">{p.reports_count ?? 0}</span>,
    },
    {
      key: 'updated_at',
      header: 'Updated',
      sortable: true,
      exportValue: (p) => formatKarachiTime(p.updated_at),
      render: (p) => (
        <span className="text-xs text-[var(--text-2)]" title={formatKarachiTime(p.updated_at)}>
          {formatRelativeTime(p.updated_at)}
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      align: 'right',
      render: (p) =>
        canModerate ? (
          <div className="inline-flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
            <button
              type="button"
              title="View read-only (audited)"
              onClick={() => setModal({ type: 'view', project: p })}
              className="p-1.5 rounded-[6px] hover:bg-[#FAF8F5] text-ink-700 cursor-pointer"
            >
              <Eye className="h-3.5 w-3.5" />
            </button>
            {p.deleted ? (
              <button
                type="button"
                title="Restore project"
                onClick={() => setModal({ type: 'restore', project: p })}
                className="p-1.5 rounded-[6px] hover:bg-[#FAF8F5] text-emerald-700 cursor-pointer"
              >
                <RotateCcw className="h-3.5 w-3.5" />
              </button>
            ) : (
              <button
                type="button"
                title="Hide project"
                onClick={() => setModal({ type: 'hide', project: p })}
                className="p-1.5 rounded-[6px] hover:bg-[#FAF8F5] text-rose-700 cursor-pointer"
              >
                <EyeOff className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        ) : (
          <span className="text-[11px] text-[var(--text-2)]">Read-only</span>
        ),
    },
  ];

  const jobCols: DataTableColumn<AdminJobItem>[] = [
    {
      key: 'job_id',
      header: 'Job ID',
      render: (j) => <span className="font-mono text-xs text-ink-900">{j.job_id}</span>,
    },
    {
      key: 'owner',
      header: 'Owner',
      render: (j) => <span className="font-mono text-xs text-[var(--text-2)]">{maskEmail(j.owner?.email)}</span>,
    },
    {
      key: 'status',
      header: 'Status',
      render: (j) => <StatusBadge status={j.status} />,
    },
    {
      key: 'stage',
      header: 'Stage & Progress',
      render: (j) => (
        <div className="space-y-1">
          <span className="text-xs text-ink-900">
            {j.stage} ({j.progress}%)
          </span>
          {j.error && (
            <div>
              <button
                type="button"
                onClick={() => setExpandedJobId(expandedJobId === j.job_id ? null : j.job_id)}
                className="text-[11px] font-semibold text-rose-700 hover:underline cursor-pointer"
              >
                {expandedJobId === j.job_id ? 'Hide error' : 'Show error'}
              </button>
              {expandedJobId === j.job_id && (
                <div className="mt-1 p-2 rounded bg-rose-50 border border-rose-200 text-[11px] font-mono text-rose-800 space-y-1 max-w-sm">
                  <p className="break-words">{j.error}</p>
                  <button
                    type="button"
                    onClick={() => {
                      void navigator.clipboard?.writeText(j.error || '');
                      setToast({ type: 'success', msg: 'Error copied.' });
                    }}
                    className="inline-flex items-center gap-1 text-[10px] font-semibold underline cursor-pointer"
                  >
                    <Copy className="h-3 w-3" /> Copy
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      ),
    },
    {
      key: 'seconds',
      header: 'Duration',
      align: 'right',
      render: (j) => <span className="font-mono text-xs">{formatDuration(j.seconds)}</span>,
    },
  ];

  const watchCols: DataTableColumn<QualityWatchItem>[] = [
    {
      key: 'title',
      header: 'Project / Pattern',
      render: (w) => (
        <div>
          <p className="font-semibold text-ink-900">{w.title || w.root_id}</p>
          <p className="text-[11px] text-[var(--text-2)]">{w.pattern || w.issue}</p>
        </div>
      ),
    },
    {
      key: 'occurrences',
      header: 'Occurrences',
      align: 'right',
      render: (w) => <span className="font-mono font-semibold text-ink-900">{w.occurrences}</span>,
    },
    {
      key: 'actions',
      header: 'Actions',
      align: 'right',
      render: (w) => (
        <div className="inline-flex items-center justify-end gap-2">
          {w.root_id && (
            <Link
              to={`/app/workspace?project_id=${encodeURIComponent(w.root_id)}${w.version ? `&version=${w.version}` : ''}&admin=1`}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-[6px] border border-[var(--border)] bg-white hover:bg-[#FAF8F5] text-xs font-medium text-ink-900"
            >
              <ExternalLink className="h-3 w-3" /> Open project
            </Link>
          )}
          {canModerate && (
            <Button
              variant="secondary"
              size="sm"
              leftIcon={<Flag className="h-3.5 w-3.5" />}
              onClick={() => setModal({ type: 'reportWatch', item: w })}
            >
              Report to engineering
            </Button>
          )}
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6 max-w-[1440px] mx-auto animate-fade-rise">
      {toast && <Toast tone={toast.type === 'error' ? 'danger' : 'success'} title={toast.msg} onDismiss={() => setToast(null)} />}

      <AdminPageHeader
        title="Project Monitoring"
        purpose="Monitor user projects, live generation jobs, and recurring quality anomalies."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Project Monitoring' }]}
        actions={
          values.tab === 'jobs' ? (
            <div className="flex items-center gap-2">
              <label className="inline-flex items-center gap-1.5 text-xs text-ink-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={autoRefresh}
                  onChange={(e) => setAutoRefresh(e.target.checked)}
                />
                Auto-refresh 10s
              </label>
              <Button variant="secondary" size="sm" onClick={() => void jobsQuery.refetch()} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
                Refresh
              </Button>
            </div>
          ) : (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => void (values.tab === 'watch' ? watchQuery.refetch() : projectsQuery.refetch())}
              leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
            >
              Refresh
            </Button>
          )
        }
      />

      <Tabs
        activeId={values.tab}
        onChange={(tab) => setValues({ tab, page: '1' })}
        items={[
          { id: 'projects', label: 'Projects' },
          { id: 'jobs', label: 'Live Jobs' },
          { id: 'pro_jobs', label: 'Jobs & Bids' },
          { id: 'watch', label: 'Quality Watch' },
        ]}
      />

      {values.tab === 'projects' && (
        <>
          <FilterBar
            search={values.q}
            onSearchChange={(q) => setValues({ q })}
            searchPlaceholder="Search project title or owner..."
            onClearAll={resetAll}
          >
            <select
              value={values.status}
              onChange={(e) => setValues({ status: e.target.value })}
              className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs bg-white"
            >
              <option value="">All statuses</option>
              <option value="PASS">PASS</option>
              <option value="NEEDS_USER_CHOICE">Needs choice</option>
              <option value="NO_VALID_DESIGN">No valid design</option>
            </select>
            <select
              value={values.deleted}
              onChange={(e) => setValues({ deleted: e.target.value })}
              className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs bg-white"
            >
              <option value="">Active + Hidden</option>
              <option value="false">Active only</option>
              <option value="true">Hidden only</option>
            </select>
          </FilterBar>

          <AdminStateGate query={projectsQuery} skeletonRows={5}>
            {(data) => (
              <DataTable
                columns={projectCols}
                rows={data.items}
                rowKey={(p) => p.root_id}
                page={data.page}
                pageSize={data.page_size}
                total={data.total}
                sort={values.sort}
                onSortChange={(sort) => setValues({ sort })}
                onPageChange={(p) => setValues({ page: String(p) }, false)}
                exportFilename="archicraft-projects.csv"
                emptyText="No projects match your filters."
              />
            )}
          </AdminStateGate>
        </>
      )}

      {values.tab === 'jobs' && (
        <AdminStateGate query={jobsQuery} skeletonRows={5}>
          {(data) => (
            <DataTable
              columns={jobCols}
              rows={data.items}
              rowKey={(j) => j.job_id}
              page={data.page}
              pageSize={data.page_size}
              total={data.total}
              onPageChange={(p) => setValues({ page: String(p) }, false)}
              emptyText="No generation jobs found."
            />
          )}
        </AdminStateGate>
      )}

      {values.tab === 'pro_jobs' && (
        <>
          <FilterBar
            search={values.q}
            onSearchChange={(q) => setValues({ q })}
            searchPlaceholder="Search job title, homeowner, or city..."
            onClearAll={resetAll}
          />
          <AdminStateGate query={proJobsQuery} skeletonRows={5}>
            {(data) => (
              <DataTable
                columns={proJobCols}
                rows={data.items}
                rowKey={(j) => String(j.id)}
                page={data.page}
                pageSize={data.page_size}
                total={data.total}
                onPageChange={() => {}}
                emptyText="No open homeowner jobs found."
              />
            )}
          </AdminStateGate>
        </>
      )}

      {values.tab === 'watch' && (
        <AdminStateGate query={watchQuery} skeletonRows={4}>
          {(data) => (
            <DataTable
              columns={watchCols}
              rows={data.items}
              rowKey={(w) => w.id}
              page={data.page}
              pageSize={data.page_size}
              total={data.total}
              onPageChange={(p) => setValues({ page: String(p) }, false)}
              emptyText="No recurring quality issues flagged."
            />
          )}
        </AdminStateGate>
      )}

      <ConfirmActionModal
        open={!!modal}
        onClose={() => setModal(null)}
        title={
          modal?.type === 'view'
            ? `View project ${modal.project.title || modal.project.root_id} (read-only)`
            : modal?.type === 'hide'
              ? `Hide project ${modal.project.title || modal.project.root_id}`
              : modal?.type === 'restore'
                ? `Restore project ${modal.project.title || modal.project.root_id}`
                : modal?.type === 'reportWatch'
                  ? 'Report quality issue to engineering'
                  : ''
        }
        description={
          modal?.type === 'view'
            ? 'Opening a user’s design is privacy-sensitive and recorded in the audit log.'
            : 'Provide a clear audit reason.'
        }
        confirmLabel={
          modal?.type === 'view'
            ? 'Open Read-Only Workspace'
            : modal?.type === 'hide'
              ? 'Hide Project'
              : modal?.type === 'restore'
                ? 'Restore Project'
                : 'Send Engineering Report'
        }
        destructive={modal?.type === 'hide'}
        onConfirm={async (reason) => {
          if (!modal) return;
          if (modal.type === 'view') {
            const res = await adminApi.viewProjectReadOnly(modal.project.root_id, reason);
            window.open(res.design_url, '_blank', 'noopener,noreferrer');
            setToast({ type: 'success', msg: 'Opened read-only workspace (audited).' });
          } else if (modal.type === 'hide') {
            await adminApi.hideProject(modal.project.root_id, reason);
            setToast({ type: 'success', msg: 'Project hidden.' });
            await projectsQuery.refetch();
          } else if (modal.type === 'restore') {
            await adminApi.restoreProject(modal.project.root_id, reason);
            setToast({ type: 'success', msg: 'Project restored.' });
            await projectsQuery.refetch();
          } else if (modal.type === 'reportWatch') {
            if (modal.item.root_id) {
              await adminApi.reportQualityWatch([modal.item.root_id], modal.item.issue, reason);
              setToast({ type: 'success', msg: 'Reported to engineering.' });
            } else {
              setToast({ type: 'error', msg: 'No project ID is linked to this item.' });
            }
          }
        }}
      />
    </div>
  );
};

export const AdminProjectsPage: React.FC = () => (
  <RequireScope scope={['moderator', 'analyst']}>
    <AdminProjectsContent />
  </RequireScope>
);
