import React, { useMemo, useState } from 'react';
import { Download, Lock } from 'lucide-react';
import { Button, Card, Toast } from '../../../design-system';
import { adminApi, type AdminAuditItem } from '../adminApi';
import { useAdminQuery, useUrlQueryState } from '../useAdminQuery';
import { AdminPageHeader } from '../components/AdminPageHeader';
import { AdminStateGate } from '../components/NotEnabledState';
import { DataTable, type DataTableColumn } from '../components/DataTable';
import { FilterBar, type FilterChip } from '../components/FilterBar';
import { DetailDrawer } from '../components/DetailDrawer';
import { DiffView } from '../components/DiffView';
import { StatusBadge } from '../components/StatusBadge';
import { formatKarachiTime, maskEmail, maskIp } from '../components/formatters';

const DEFAULT_FILTERS = {
  q: '',
  actor_id: '',
  action: '',
  target_type: '',
  target_id: '',
  result: '',
  from: '',
  to: '',
  page: '1',
  sort: '',
};

export const AdminAuditPage: React.FC = () => {
  const { values, setValues, resetAll } = useUrlQueryState(DEFAULT_FILTERS);
  const [selectedRow, setSelectedRow] = useState<AdminAuditItem | null>(null);
  const [exporting, setExporting] = useState(false);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const pageNum = Math.max(1, Number(values.page) || 1);
  const pageSize = 25;

  const query = useAdminQuery(
    () =>
      adminApi.getAudit({
        q: values.q,
        actor_id: values.actor_id,
        action: values.action,
        target_type: values.target_type,
        target_id: values.target_id,
        result: values.result,
        from: values.from,
        to: values.to,
        sort: values.sort,
        page: pageNum,
        page_size: pageSize,
      }),
    '/api/admin/audit',
    [
      values.q,
      values.actor_id,
      values.action,
      values.target_type,
      values.target_id,
      values.result,
      values.from,
      values.to,
      values.sort,
      pageNum,
    ]
  );

  const handleExportCsv = async () => {
    setExporting(true);
    try {
      const blob = await adminApi.exportAuditCsv({
        q: values.q,
        actor_id: values.actor_id,
        action: values.action,
        target_type: values.target_type,
        target_id: values.target_id,
        result: values.result,
        from: values.from,
        to: values.to,
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `archicraft-audit-${new Date().toISOString().slice(0, 10)}.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setToast({ type: 'success', msg: 'Audit CSV exported (this export is recorded in the audit log).' });
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Failed to export CSV.' });
    } finally {
      setExporting(false);
    }
  };

  const chips: FilterChip[] = useMemo(() => {
    const list: FilterChip[] = [];
    if (values.action) list.push({ key: 'action', label: `Action: ${values.action}`, onRemove: () => setValues({ action: '' }) });
    if (values.result) list.push({ key: 'result', label: `Result: ${values.result}`, onRemove: () => setValues({ result: '' }) });
    if (values.from || values.to) {
      list.push({
        key: 'dates',
        label: `${values.from || '…'} → ${values.to || '…'}`,
        onRemove: () => setValues({ from: '', to: '' }),
      });
    }
    return list;
  }, [values.action, values.result, values.from, values.to, setValues]);

  const columns: DataTableColumn<AdminAuditItem>[] = [
    {
      key: 'at',
      header: 'Time (PKT)',
      sortable: true,
      exportValue: (a) => formatKarachiTime(a.at),
      render: (a) => <span className="font-mono text-xs whitespace-nowrap">{formatKarachiTime(a.at)}</span>,
    },
    {
      key: 'actor',
      header: 'Actor',
      exportValue: (a) => a.actor?.email_masked || a.actor?.email || String(a.actor?.id ?? ''),
      render: (a) => (
        <div className="space-y-0.5">
          <p className="font-mono text-xs text-ink-900">
            {a.actor?.email_masked || (a.actor?.email ? maskEmail(a.actor.email) : String(a.actor?.id ?? '—'))}
          </p>
          {a.scope_used && <p className="text-[10px] font-mono text-[var(--text-2)]">{a.scope_used}</p>}
        </div>
      ),
    },
    {
      key: 'action',
      header: 'Action',
      sortable: true,
      exportValue: (a) => a.action_label || a.action,
      render: (a) => (
        <span className="font-mono text-xs font-semibold px-2 py-0.5 rounded bg-[#FAF8F5] border border-[var(--border)] text-ink-900">
          {a.action_label || a.action}
        </span>
      ),
    },
    {
      key: 'target',
      header: 'Target',
      exportValue: (a) => `${a.target_type}:${a.target_id}`,
      render: (a) => (
        <span className="font-mono text-xs text-[var(--text-2)]">
          {a.target_type}:{a.target_id}
        </span>
      ),
    },
    {
      key: 'result',
      header: 'Result',
      render: (a) => <StatusBadge status={a.result === 'denied' ? 'Failed' : 'Done'} />,
    },
    {
      key: 'ip',
      header: 'IP',
      render: (a) => <span className="font-mono text-xs text-[var(--text-2)]">{maskIp(a.ip)}</span>,
    },
    {
      key: 'reason',
      header: 'Reason',
      exportValue: (a) => a.reason || '',
      render: (a) => <p className="text-xs text-ink-900 max-w-[260px] truncate">{a.reason || '—'}</p>,
    },
  ];

  return (
    <div className="space-y-6 max-w-[1440px] mx-auto animate-fade-rise">
      {toast && <Toast tone={toast.type === 'error' ? 'danger' : 'success'} title={toast.msg} onDismiss={() => setToast(null)} />}

      <AdminPageHeader
        title="Audit Logs"
        purpose="Immutable accountability record of every administrative action and sensitive read."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Audit Logs' }]}
        actions={
          <Button variant="secondary" size="sm" onClick={() => void handleExportCsv()} disabled={exporting} leftIcon={<Download className="h-3.5 w-3.5" />}>
            {exporting ? 'Exporting…' : 'Export CSV'}
          </Button>
        }
      />

      <Card padding="sm" className="rounded-[12px] bg-[#FAF8F5] border-[var(--border)] flex items-center gap-2.5 text-xs text-ink-700">
        <Lock className="h-4 w-4 shrink-0 text-ink-700" aria-hidden="true" />
        <span>Entries cannot be edited or deleted. Retained for 2 years.</span>
      </Card>

      <FilterBar
        search={values.q}
        onSearchChange={(q) => setValues({ q })}
        searchPlaceholder="Search reason, actor, or target..."
        dateFrom={values.from}
        dateTo={values.to}
        onDateRangeChange={(from, to) => setValues({ from, to })}
        chips={chips}
        onClearAll={resetAll}
      >
        <input
          type="text"
          value={values.action}
          onChange={(e) => setValues({ action: e.target.value })}
          placeholder="Action (e.g. user.suspend)"
          className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs"
        />
        <select
          value={values.result}
          onChange={(e) => setValues({ result: e.target.value })}
          className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs bg-white"
        >
          <option value="">All results</option>
          <option value="success">Success</option>
          <option value="denied">Denied</option>
        </select>
        <button
          type="button"
          onClick={() => setValues({ result: 'denied' })}
          className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs font-medium text-ink-700 hover:bg-[#FAF8F5] cursor-pointer"
        >
          Preset: Denied only
        </button>
      </FilterBar>

      <AdminStateGate query={query} skeletonRows={5}>
        {(data) => (
          <DataTable
            columns={columns}
            rows={data.items}
            rowKey={(a) => String(a.id)}
            page={data.page}
            pageSize={data.page_size}
            total={data.total}
            sort={values.sort}
            onSortChange={(sort) => setValues({ sort })}
            onPageChange={(p) => setValues({ page: String(p) }, false)}
            onRowClick={(row) => setSelectedRow(row)}
            emptyText="No audit log entries match your filters."
          />
        )}
      </AdminStateGate>

      <DetailDrawer
        open={!!selectedRow}
        onClose={() => setSelectedRow(null)}
        title={selectedRow?.action_label || selectedRow?.action || 'Audit Event'}
        subtitle={selectedRow ? `${formatKarachiTime(selectedRow.at)} · ${maskIp(selectedRow.ip)}` : undefined}
      >
        {selectedRow && (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 p-3 rounded-[8px] bg-[#FAF8F5] border border-[var(--border)]">
              <div>
                <p className="text-[10px] uppercase text-[var(--text-2)] font-semibold">Actor</p>
                <p className="font-mono text-ink-900">{selectedRow.actor?.email || String(selectedRow.actor?.id)}</p>
              </div>
              <div>
                <p className="text-[10px] uppercase text-[var(--text-2)] font-semibold">Target</p>
                <p className="font-mono text-ink-900">{selectedRow.target_type}:{selectedRow.target_id}</p>
              </div>
              <div>
                <p className="text-[10px] uppercase text-[var(--text-2)] font-semibold">Scope Used</p>
                <p className="font-mono text-ink-900">{selectedRow.scope_used || '—'}</p>
              </div>
              <div>
                <p className="text-[10px] uppercase text-[var(--text-2)] font-semibold">Result</p>
                <StatusBadge status={selectedRow.result === 'denied' ? 'Failed' : 'Done'} />
              </div>
            </div>

            <div className="space-y-1">
              <p className="font-semibold text-ink-900">Reason</p>
              <p className="p-2.5 rounded-[8px] bg-[#FAF8F5] border border-[var(--border)] text-ink-900">
                {selectedRow.reason || '—'}
              </p>
            </div>

            {selectedRow.diff && (
              <div className="space-y-1.5">
                <p className="font-semibold text-ink-900">Changes</p>
                <DiffView diff={selectedRow.diff} />
              </div>
            )}

            <div className="space-y-1.5">
              <p className="font-semibold text-ink-900">Full Event Details</p>
              <pre className="p-3 rounded-[8px] bg-[#FAF8F5] border border-[var(--border)] text-[11px] font-mono overflow-x-auto text-ink-900">
                {JSON.stringify(selectedRow.details || {}, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </DetailDrawer>
    </div>
  );
};
