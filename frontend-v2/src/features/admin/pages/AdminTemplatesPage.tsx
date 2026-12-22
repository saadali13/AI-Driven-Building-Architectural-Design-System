import React, { useEffect, useState } from 'react';
import { CheckCircle2, Image, Play, Plus, Trash2 } from 'lucide-react';
import { Button, Card, Toast } from '../../../design-system';
import { adminApi } from '../adminApi';
import { useAdminQuery, useUrlQueryState } from '../useAdminQuery';
import { RequireScope } from '../scopes';
import { AdminPageHeader } from '../components/AdminPageHeader';
import { AdminStateGate } from '../components/NotEnabledState';
import { FilterBar } from '../components/FilterBar';
import { StatusBadge } from '../components/StatusBadge';
import { ConfirmActionModal } from '../components/ConfirmActionModal';
import { PendingApprovalBanner } from '../components/PendingApprovalBanner';
import { DetailDrawer } from '../components/DetailDrawer';
import { DiffView } from '../components/DiffView';

const AdminTemplatesContent: React.FC = () => {
  const { values, setValues, resetAll } = useUrlQueryState({ q: '', status: '', page: '1' });
  const pageNum = Math.max(1, Number(values.page) || 1);

  const query = useAdminQuery(
    () => adminApi.getTemplates({ q: values.q, status: values.status, page: pageNum, page_size: 24 }),
    '/api/admin/templates',
    [values.q, values.status, pageNum]
  );

  const [pollingId, setPollingId] = useState<string | null>(null);
  const [editing, setEditing] = useState<Record<string, any> | null>(null);
  const [historyTemplate, setHistoryTemplate] = useState<Record<string, any> | null>(null);
  const [modal, setModal] = useState<{
    action: 'save' | 'validate' | 'publish' | 'unpublish' | 'archive' | 'delete' | 'gallery';
    template: Record<string, any>;
    plot?: string;
  } | null>(null);
  const [pendingId, setPendingId] = useState<string | number | null>(null);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  useEffect(() => {
    if (!pollingId) return;
    const timer = window.setInterval(async () => {
      try {
        const res: any = await adminApi.getTemplate(pollingId);
        const st = res?.validation?.status;
        if (st && st !== 'queued' && st !== 'running') {
          setPollingId(null);
          setToast({ type: 'success', msg: `Validation finished: ${st}` });
          await query.refetch();
        }
      } catch {
        setPollingId(null);
      }
    }, 2000);
    return () => window.clearInterval(timer);
  }, [pollingId, query]);

  const openNew = () => {
    setEditing({
      name: '',
      description: '',
      category: '5_marla',
      plot_width_ft: 25,
      plot_length_ft: 45,
      floors: 2,
      bedrooms: 3,
      bathrooms: 3,
      style: 'modern',
      prompt: '',
    });
  };

  return (
    <div className="space-y-6 max-w-[1440px] mx-auto animate-fade-rise">
      {toast && <Toast tone={toast.type === 'error' ? 'danger' : 'success'} title={toast.msg} onDismiss={() => setToast(null)} />}

      <AdminPageHeader
        title="Template Management"
        purpose="Curate, validate, and publish starter architectural templates and landing gallery renders."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Template Management' }]}
        actions={
          <Button variant="primary" size="sm" leftIcon={<Plus className="h-3.5 w-3.5" />} onClick={openNew}>
            New Template
          </Button>
        }
      />

      <PendingApprovalBanner pendingChangeId={pendingId} onDismiss={() => setPendingId(null)} />

      <FilterBar
        search={values.q}
        onSearchChange={(q) => setValues({ q })}
        searchPlaceholder="Search templates..."
        onClearAll={resetAll}
      >
        <select
          value={values.status}
          onChange={(e) => setValues({ status: e.target.value })}
          className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs bg-white"
        >
          <option value="">All statuses</option>
          <option value="draft">Draft</option>
          <option value="published">Published</option>
          <option value="archived">Archived</option>
        </select>
      </FilterBar>

      <AdminStateGate query={query} skeletonRows={3}>
        {(data) =>
          data.items.length === 0 ? (
            <Card padding="lg" className="rounded-[12px] bg-white text-center text-xs text-[var(--text-2)]">
              No templates match your filters.
            </Card>
          ) : (
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {data.items.map((tpl: any) => {
                const valStatus = tpl.validation?.status || 'not_validated';
                const canPublish = Boolean(tpl.can_publish);
                const isPublished = String(tpl.status).toLowerCase() === 'published';
                return (
                  <Card key={String(tpl.id)} padding="md" className="rounded-[12px] bg-white space-y-3 flex flex-col">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-bold text-ink-900">{tpl.name}</h3>
                        <p className="text-[11px] text-[var(--text-2)]">
                          {tpl.plot_width_ft}×{tpl.plot_length_ft} ft · {tpl.floors} floors · {tpl.bedrooms}B/{tpl.bathrooms}Ba · {tpl.style}
                        </p>
                      </div>
                      <StatusBadge status={String(tpl.status || 'draft')} />
                    </div>
                    <p className="text-[11px] font-mono text-[var(--text-2)]">
                      Validation: {valStatus} {pollingId === tpl.id ? '(polling…)' : ''}
                    </p>
                    <div className="flex flex-wrap gap-1.5 pt-2 border-t border-[var(--border)] mt-auto">
                      <Button variant="secondary" size="sm" onClick={() => setEditing(tpl)}>
                        Edit
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        leftIcon={<Play className="h-3 w-3" />}
                        onClick={() => setModal({ action: 'validate', template: tpl })}
                      >
                        Validate
                      </Button>
                      {!isPublished ? (
                        <Button
                          variant="primary"
                          size="sm"
                          disabled={!canPublish}
                          title={!canPublish ? 'Publish requires validation PASS and consistency_ok=true' : undefined}
                          leftIcon={<CheckCircle2 className="h-3 w-3" />}
                          onClick={() => setModal({ action: 'publish', template: tpl })}
                        >
                          Publish
                        </Button>
                      ) : (
                        <>
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => setModal({ action: 'unpublish', template: tpl })}
                          >
                            Unpublish
                          </Button>
                          <Button
                            variant="secondary"
                            size="sm"
                            leftIcon={<Image className="h-3 w-3" />}
                            onClick={() => setModal({ action: 'gallery', template: tpl, plot: tpl.category || '5m' })}
                          >
                            Set Gallery
                          </Button>
                        </>
                      )}
                      <Button
                        variant="danger"
                        size="sm"
                        leftIcon={<Trash2 className="h-3 w-3" />}
                        onClick={() => setModal({ action: 'delete', template: tpl })}
                      >
                        Delete
                      </Button>
                      <button
                        type="button"
                        onClick={() => setHistoryTemplate(tpl)}
                        className="text-[11px] font-semibold text-[var(--primary)] hover:underline ml-auto cursor-pointer"
                      >
                        History
                      </button>
                    </div>
                  </Card>
                );
              })}
            </div>
          )
        }
      </AdminStateGate>

      <DetailDrawer
        open={!!editing}
        onClose={() => setEditing(null)}
        title={editing?.id ? `Edit Template: ${editing.name}` : 'New Template'}
        subtitle="Publish is gated on validation PASS and consistency_ok=true."
      >
        {editing && (
          <div className="space-y-3 text-xs">
            <div className="space-y-1">
              <label className="font-semibold text-ink-900">Template Name</label>
              <input
                type="text"
                value={editing.name || ''}
                onChange={(e) => setEditing({ ...editing, name: e.target.value })}
                className="w-full h-9 px-3 rounded-[8px] border border-[var(--border)]"
              />
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              <div className="space-y-1">
                <label className="font-semibold text-ink-900">Width (ft)</label>
                <input
                  type="number"
                  value={editing.plot_width_ft ?? 25}
                  onChange={(e) => setEditing({ ...editing, plot_width_ft: Number(e.target.value) })}
                  className="w-full h-9 px-3 rounded-[8px] border border-[var(--border)]"
                />
              </div>
              <div className="space-y-1">
                <label className="font-semibold text-ink-900">Length (ft)</label>
                <input
                  type="number"
                  value={editing.plot_length_ft ?? 45}
                  onChange={(e) => setEditing({ ...editing, plot_length_ft: Number(e.target.value) })}
                  className="w-full h-9 px-3 rounded-[8px] border border-[var(--border)]"
                />
              </div>
            </div>
            <div className="space-y-1">
              <label className="font-semibold text-ink-900">Prompt Text</label>
              <textarea
                rows={3}
                value={editing.prompt || ''}
                onChange={(e) => setEditing({ ...editing, prompt: e.target.value })}
                className="w-full p-2.5 rounded-[8px] border border-[var(--border)]"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="secondary" size="sm" onClick={() => setEditing(null)}>Cancel</Button>
              <Button variant="primary" size="sm" onClick={() => setModal({ action: 'save', template: editing })}>
                Save Template
              </Button>
            </div>
          </div>
        )}
      </DetailDrawer>

      <DetailDrawer
        open={!!historyTemplate}
        onClose={() => setHistoryTemplate(null)}
        title={`Version History: ${historyTemplate?.name || ''}`}
      >
        {historyTemplate && <DiffView diff={historyTemplate.last_diff || null} />}
      </DetailDrawer>

      <ConfirmActionModal
        open={!!modal}
        onClose={() => setModal(null)}
        title={modal ? `${modal.action.toUpperCase()}: ${modal.template.name || 'Template'}` : ''}
        description="Provide an audit reason for this template change."
        consequence={
          modal?.action === 'delete' && modal.template.ever_published
            ? 'Deleting a previously published template triggers the two-person approval rule.'
            : undefined
        }
        confirmLabel="Confirm"
        destructive={modal?.action === 'delete' || modal?.action === 'archive'}
        onConfirm={async (reason) => {
          if (!modal) return;
          if (modal.action === 'save') {
            await adminApi.saveTemplate(modal.template, reason);
            setEditing(null);
            setToast({ type: 'success', msg: 'Template saved.' });
          } else if (modal.action === 'validate') {
            const res = await adminApi.validateTemplate(modal.template.id, reason);
            setPollingId(String(modal.template.id));
            setToast({ type: 'success', msg: `Validation started (job ${res.job_id}). Polling every 2s…` });
          } else if (modal.action === 'publish') {
            await adminApi.publishTemplate(modal.template.id, reason);
            setToast({ type: 'success', msg: 'Template published.' });
          } else if (modal.action === 'unpublish') {
            await adminApi.unpublishTemplate(modal.template.id, reason);
            setToast({ type: 'success', msg: 'Template unpublished.' });
          } else if (modal.action === 'archive') {
            await adminApi.archiveTemplate(modal.template.id, reason);
            setToast({ type: 'success', msg: 'Template archived.' });
          } else if (modal.action === 'delete') {
            const res = await adminApi.deleteTemplate(modal.template.id, reason);
            if (typeof res === 'object' && res && 'pending_change_id' in res) {
              setPendingId(res.pending_change_id);
              setToast({ type: 'success', msg: 'Waiting for a second administrator.' });
            } else {
              setToast({ type: 'success', msg: 'Template deleted.' });
            }
          } else if (modal.action === 'gallery') {
            await adminApi.setGalleryTemplate(modal.plot || '5m', modal.template.id, reason);
            setToast({ type: 'success', msg: 'Updated public landing gallery image.' });
          }
          await query.refetch();
        }}
      />
    </div>
  );
};

export const AdminTemplatesPage: React.FC = () => (
  <RequireScope scope="data_steward">
    <AdminTemplatesContent />
  </RequireScope>
);
