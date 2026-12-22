import React, { useState } from 'react';
import { Info } from 'lucide-react';
import { Button, Card, Toast } from '../../../design-system';
import { adminApi } from '../adminApi';
import { useAdminQuery, useUrlQueryState } from '../useAdminQuery';
import { RequireScope } from '../scopes';
import { AdminPageHeader } from '../components/AdminPageHeader';
import { AdminStateGate } from '../components/NotEnabledState';
import { DataTable, type DataTableColumn } from '../components/DataTable';
import { FilterBar } from '../components/FilterBar';
import { StatusBadge } from '../components/StatusBadge';
import { DetailDrawer } from '../components/DetailDrawer';
import { Timeline } from '../components/Timeline';
import { ConfirmActionModal } from '../components/ConfirmActionModal';
import { formatKarachiTime } from '../components/formatters';

const AdminComplaintsContent: React.FC = () => {
  const { values, setValues, resetAll } = useUrlQueryState({
    q: '',
    status: '',
    priority: '',
    category: '',
    assignee: '',
    sla: '',
    page: '1',
  });
  const pageNum = Math.max(1, Number(values.page) || 1);

  const query = useAdminQuery(
    () =>
      adminApi.getComplaints({
        q: values.q,
        status: values.status,
        priority: values.priority,
        category: values.category,
        assignee: values.assignee || undefined,
        sla: values.sla || undefined,
        page: pageNum,
        page_size: 25,
      }),
    '/api/admin/complaints',
    [values.q, values.status, values.priority, values.category, values.assignee, values.sla, pageNum]
  );

  const [detail, setDetail] = useState<Record<string, any> | null>(null);
  const [replyText, setReplyText] = useState('');
  const [resolutionSummary, setResolutionSummary] = useState('');
  const [modalAction, setModalAction] = useState<'reply' | 'note' | 'resolve' | null>(null);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const openTicket = async (row: Record<string, any>) => {
    try {
      const full: any = await adminApi.getComplaint(row.id);
      setDetail(full);
      const t = full?.complaint || full;
      setResolutionSummary(String(t?.resolution || ''));
    } catch {
      setDetail(row);
      setResolutionSummary(String((row as any)?.resolution || ''));
    }
  };

  const columns: DataTableColumn<Record<string, any>>[] = [
    { key: 'id', header: 'Ticket', render: (c) => <span className="font-mono text-xs font-semibold">#{String(c.id)}</span> },
    { key: 'subject', header: 'Subject', render: (c) => <span className="font-medium text-ink-900">{String(c.subject)}</span> },
    { key: 'category', header: 'Category', render: (c) => <span className="text-xs capitalize">{String(c.category || '—')}</span> },
    { key: 'priority', header: 'Priority', render: (c) => <StatusBadge status={String(c.priority || 'Normal')} /> },
    { key: 'status', header: 'Status', render: (c) => <StatusBadge status={String(c.status || 'New')} /> },
    {
      key: 'created_at',
      header: 'SLA / Opened',
      render: (c) => (
        <span className={`text-xs ${c.sla_breached ? 'text-[var(--danger)] font-semibold' : 'text-[var(--text-2)]'}`}>
          {formatKarachiTime(c.created_at)} {c.sla_breached ? '(SLA breached)' : ''}
        </span>
      ),
    },
  ];

  const ticket = detail?.complaint || detail;

  return (
    <div className="space-y-6 max-w-[1440px] mx-auto animate-fade-rise">
      {toast && <Toast tone={toast.type === 'error' ? 'danger' : 'success'} title={toast.msg} onDismiss={() => setToast(null)} />}

      <AdminPageHeader
        title="Disputes & Complaints"
        purpose="Investigate user disputes and platform complaints with 24h first-response / 7d resolution SLA tracking."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Disputes & Complaints' }]}
      />

      <Card padding="sm" className="rounded-[12px] bg-[#FAF8F5] border-[var(--border)] flex items-center gap-2 text-xs text-ink-700">
        <Info className="h-4 w-4 shrink-0 text-[var(--primary)]" />
        <span>ArchiCraft AI does not hold payments. Payment disputes receive guidance only (no refunds UI).</span>
      </Card>

      <FilterBar
        search={values.q}
        onSearchChange={(q) => setValues({ q })}
        searchPlaceholder="Search ticket ID or subject..."
        onClearAll={resetAll}
      >
        <select
          value={values.status}
          onChange={(e) => setValues({ status: e.target.value })}
          className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs bg-white"
        >
          <option value="">All statuses</option>
          <option value="new">New</option>
          <option value="assigned">Assigned</option>
          <option value="waiting_on_user">Waiting on user</option>
          <option value="investigating">Investigating</option>
          <option value="resolved">Resolved</option>
          <option value="closed">Closed</option>
        </select>
        <select
          value={values.priority}
          onChange={(e) => setValues({ priority: e.target.value })}
          className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs bg-white"
        >
          <option value="">All priorities</option>
          <option value="low">Low</option>
          <option value="normal">Normal</option>
          <option value="high">High</option>
          <option value="urgent">Urgent</option>
        </select>
        <label className="inline-flex items-center gap-1.5 text-xs text-ink-700 cursor-pointer">
          <input
            type="checkbox"
            checked={values.sla === 'breached'}
            onChange={(e) => setValues({ sla: e.target.checked ? 'breached' : '' })}
          />
          SLA breached only
        </label>
      </FilterBar>

      <AdminStateGate query={query} skeletonRows={4}>
        {(data) => (
          <DataTable
            columns={columns}
            rows={data.items}
            rowKey={(c) => String(c.id)}
            page={data.page}
            pageSize={data.page_size}
            total={data.total}
            onPageChange={(p) => setValues({ page: String(p) }, false)}
            onRowClick={(c) => void openTicket(c)}
            emptyText="No complaints or disputes in queue."
          />
        )}
      </AdminStateGate>

      <DetailDrawer
        open={!!ticket}
        onClose={() => setDetail(null)}
        title={ticket ? `Ticket #${ticket.id}: ${ticket.subject || ''}` : 'Ticket Detail'}
        subtitle={ticket ? `Category: ${ticket.category || '—'} · Priority: ${ticket.priority || 'Normal'}` : undefined}
      >
        {ticket && (
          <div className="space-y-4 text-xs">
            <Timeline items={detail?.timeline || ticket.timeline || []} emptyText="No messages on this ticket yet." />
            {ticket.resolution && (
              <div className="p-2.5 rounded-[8px] bg-emerald-50 border border-emerald-200 text-emerald-900 space-y-0.5">
                <p className="font-semibold text-[11px]">Resolution summary</p>
                <p>{String(ticket.resolution)}</p>
              </div>
            )}
            <div className="space-y-1.5">
              <label htmlFor="complaint-reply-box" className="block font-semibold text-ink-900">Reply or internal note</label>
              <textarea
                id="complaint-reply-box"
                rows={2}
                value={replyText}
                onChange={(e) => setReplyText(e.target.value)}
                placeholder="Write a reply to the user or an internal note..."
                className="w-full p-2.5 rounded-[8px] border border-[var(--border)]"
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="complaint-resolution-summary" className="block font-semibold text-ink-900">
                Resolution summary <span className="font-normal text-[var(--text-2)]">(required to resolve, min 10 chars)</span>
              </label>
              <textarea
                id="complaint-resolution-summary"
                rows={2}
                value={resolutionSummary}
                onChange={(e) => setResolutionSummary(e.target.value)}
                placeholder="Summarize how this complaint or dispute was resolved..."
                className="w-full p-2.5 rounded-[8px] border border-[var(--border)]"
              />
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" size="sm" disabled={replyText.trim().length < 2} onClick={() => setModalAction('reply')}>
                Reply to User
              </Button>
              <Button variant="secondary" size="sm" disabled={replyText.trim().length < 2} onClick={() => setModalAction('note')}>
                Add Internal Note
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={() => {
                  if (resolutionSummary.trim().length < 10) {
                    setToast({ type: 'error', msg: 'Enter a resolution summary of at least 10 characters before resolving.' });
                    return;
                  }
                  setModalAction('resolve');
                }}
              >
                Resolve Ticket
              </Button>
            </div>
          </div>
        )}
      </DetailDrawer>

      <ConfirmActionModal
        open={modalAction !== null}
        onClose={() => setModalAction(null)}
        title={
          modalAction === 'reply'
            ? `Send reply on #${ticket?.id || ''}`
            : modalAction === 'note'
              ? `Add internal note on #${ticket?.id || ''}`
              : `Resolve ticket #${ticket?.id || ''}`
        }
        description="Provide an audit reason for this ticket action."
        confirmLabel="Confirm"
        onConfirm={async (reason) => {
          if (!ticket?.id || !modalAction) return;
          if (modalAction === 'reply') {
            await adminApi.replyComplaint(ticket.id, ticket.user_id || '', replyText, reason);
            setToast({ type: 'success', msg: 'Reply sent.' });
          } else if (modalAction === 'note') {
            await adminApi.noteComplaint(ticket.id, replyText, reason);
            setToast({ type: 'success', msg: 'Internal note added.' });
          } else {
            await adminApi.setComplaintStatus(ticket.id, 'resolved', reason, resolutionSummary.trim());
            setToast({ type: 'success', msg: 'Ticket resolved.' });
            setResolutionSummary('');
            setDetail(null);
          }
          setReplyText('');
          await query.refetch();
        }}
      />
    </div>
  );
};

export const AdminComplaintsPage: React.FC = () => (
  <RequireScope scope="support">
    <AdminComplaintsContent />
  </RequireScope>
);
