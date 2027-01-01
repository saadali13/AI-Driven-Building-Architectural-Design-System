import React, { useState } from 'react';
import { BadgeCheck, Upload } from 'lucide-react';
import { Badge, Button, Card, Tabs, Toast } from '../../../design-system';
import { adminApi } from '../adminApi';
import { useAdminQuery, useUrlQueryState } from '../useAdminQuery';
import { RequireScope } from '../scopes';
import { AdminPageHeader } from '../components/AdminPageHeader';
import { AdminStateGate } from '../components/NotEnabledState';
import { DataTable, type DataTableColumn } from '../components/DataTable';
import { FilterBar } from '../components/FilterBar';
import { StatusBadge } from '../components/StatusBadge';
import { ConfirmActionModal } from '../components/ConfirmActionModal';
import { PendingApprovalBanner } from '../components/PendingApprovalBanner';
import { DetailDrawer } from '../components/DetailDrawer';
import { LineChart } from '../components/AdminCharts';
import { MarketRatesTab } from '../components/MarketRatesTab';
import { formatNumber } from '../components/formatters';

const AdminCostsContent: React.FC = () => {
  const { values, setValues, resetAll } = useUrlQueryState({
    tab: 'rates',
    q: '',
    city: '',
    status: '',
    stale: '',
    page: '1',
  });
  const pageNum = Math.max(1, Number(values.page) || 1);

  const ratesQuery = useAdminQuery(
    () =>
      adminApi.getCostRates({
        q: values.q,
        city: values.city,
        status: values.status,
        stale: values.stale === '1' ? 1 : undefined,
        page: pageNum,
        page_size: 25,
      }),
    '/api/admin/costs/rates',
    [values.tab, values.q, values.city, values.status, values.stale, pageNum]
  );
  const factorsQuery = useAdminQuery(() => adminApi.getCostFactors(), '/api/admin/costs/factors', [values.tab]);
  const allowancesQuery = useAdminQuery(() => adminApi.getCostAllowances(), '/api/admin/costs/allowances', [values.tab]);
  const citiesQuery = useAdminQuery(() => adminApi.getCostCities(), '/api/admin/costs/cities', [values.tab]);
  const submissionsQuery = useAdminQuery(
    () =>
      adminApi.getCostSubmissions({
        status: values.status,
        city: values.city,
        page: pageNum,
        page_size: 25,
      }),
    '/api/admin/costs/submissions',
    [values.tab, values.status, values.city, pageNum]
  );

  const [detail, setDetail] = useState<Record<string, any> | null>(null);
  const [proposeCost, setProposeCost] = useState<Record<string, any> | null>(null);
  const [impact, setImpact] = useState<Record<string, any> | null>(null);
  const [decideSub, setDecideSub] = useState<{ row: Record<string, any>; decision: 'approve' | 'reject' | 'withdraw' } | null>(null);
  const [applyPreview, setApplyPreview] = useState<Array<Record<string, any>> | null>(null);
  const [bulkCsvText, setBulkCsvText] = useState<string | null>(null);
  const [bulkResult, setBulkResult] = useState<Array<{ row: number; ok: boolean; errors?: string[] }> | null>(null);
  const [pendingId, setPendingId] = useState<string | number | null>(null);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const openDetail = async (row: Record<string, any>) => {
    try {
      const full = await adminApi.getCostDetail(row.id);
      setDetail(full);
    } catch {
      setDetail(row);
    }
  };

  const handleBulkFilePick = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const text = await file.text();
    setBulkCsvText(text);
    e.target.value = '';
  };

  const rateCols: DataTableColumn<Record<string, any>>[] = [
    { key: 'item', header: 'Item', render: (r) => <span className="font-semibold text-ink-900">{String(r.item)}</span> },
    { key: 'unit', header: 'Unit', render: (r) => <span className="text-xs text-[var(--text-2)]">{String(r.unit)}</span> },
    {
      key: 'rate_pkr',
      header: 'Rate (PKR)',
      align: 'right',
      render: (r) => <span className="font-mono font-semibold text-ink-900">PKR {formatNumber(Number(r.rate_pkr))}</span>,
    },
    { key: 'city', header: 'City', render: (r) => <span className="text-xs">{String(r.city || '—')}</span> },
    {
      key: 'rate_date',
      header: 'Rate Date',
      render: (r) => (
        <span className={`font-mono text-xs ${r.stale ? 'text-[var(--warning)] font-semibold' : 'text-[var(--text-2)]'}`}>
          {String(r.rate_date || '—')} {r.stale ? '(>6m)' : ''}
        </span>
      ),
    },
    {
      key: 'status_label',
      header: 'Source Status',
      render: (r) => <StatusBadge status={String(r.status_label || r.status || 'sourced')} />,
    },
    {
      key: 'actions',
      header: 'Actions',
      align: 'right',
      render: (r) => (
        <Button
          variant="secondary"
          size="sm"
          onClick={(e) => {
            e.stopPropagation();
            setImpact(null);
            setProposeCost({
              id: r.id,
              item: r.item,
              value: r.rate_pkr,
              city: r.city || 'Lahore',
              effective_date: new Date().toISOString().slice(0, 10),
              source_type: 'document',
              source_ref: r.source_doc || '',
            });
          }}
        >
          Propose Rate
        </Button>
      ),
    },
  ];

  return (
    <div className="space-y-6 max-w-[1440px] mx-auto animate-fade-rise">
      {toast && <Toast tone={toast.type === 'error' ? 'danger' : 'success'} title={toast.msg} onDismiss={() => setToast(null)} />}

      <AdminPageHeader
        title="Cost Configuration"
        purpose="Manage sourced PKR BOQ rates, quantity factors, front-works allowances, and city multipliers."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Cost Configuration' }]}
        actions={
          <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-[6px] border border-[var(--border)] bg-white text-xs font-medium text-ink-900 hover:bg-[#FAF8F5] cursor-pointer">
            <Upload className="h-3.5 w-3.5" />
            Bulk CSV Upload
            <input type="file" accept=".csv" onChange={(e) => void handleBulkFilePick(e)} className="hidden" />
          </label>
        }
      />

      <PendingApprovalBanner
        pendingChangeId={pendingId}
        message={pendingId ? 'Waiting for a second administrator to approve this cost proposal.' : undefined}
        onDismiss={() => setPendingId(null)}
      />

      {bulkResult && (
        <Card padding="md" className="rounded-[12px] bg-white space-y-2 text-xs">
          <p className="font-bold text-ink-900">CSV Validation Summary</p>
          {bulkResult.map((r) => (
            <div key={r.row} className="flex justify-between">
              <span className="font-mono">Row {r.row}</span>
              <span className={r.ok ? 'text-[var(--success)]' : 'text-[var(--danger)]'}>
                {r.ok ? 'Valid' : (r.errors || []).join(', ')}
              </span>
            </div>
          ))}
        </Card>
      )}

      <Tabs
        activeId={values.tab}
        onChange={(tab) => setValues({ tab, page: '1' })}
        items={[
          { id: 'rates', label: 'Material & Labour Rates' },
          { id: 'submissions', label: 'Contractor prices' },
          { id: 'market', label: 'Builders\' websites' },
          { id: 'factors', label: 'Quantity Factors' },
          { id: 'allowances', label: 'Front Works Allowances' },
          { id: 'cities', label: 'City Multipliers' },
        ]}
      />

      {values.tab === 'rates' && (
        <>
          <FilterBar
            search={values.q}
            onSearchChange={(q) => setValues({ q })}
            searchPlaceholder="Search item or material..."
            onClearAll={resetAll}
          >
            <input
              type="text"
              value={values.city}
              onChange={(e) => setValues({ city: e.target.value })}
              placeholder="City"
              className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs"
            />
            <label className="inline-flex items-center gap-1.5 text-xs text-ink-700 cursor-pointer">
              <input
                type="checkbox"
                checked={values.stale === '1'}
                onChange={(e) => setValues({ stale: e.target.checked ? '1' : '' })}
              />
              Stale (&gt;6 months) only
            </label>
          </FilterBar>

          <AdminStateGate query={ratesQuery} skeletonRows={5}>
            {(data) => (
              <DataTable
                columns={rateCols}
                rows={data.items}
                rowKey={(r) => String(r.id)}
                page={data.page}
                pageSize={data.page_size}
                total={data.total}
                onPageChange={(p) => setValues({ page: String(p) }, false)}
                onRowClick={(r) => void openDetail(r)}
                exportFilename="archicraft-cost-rates.csv"
                emptyText="No cost rates found."
              />
            )}
          </AdminStateGate>
        </>
      )}

      {values.tab === 'submissions' && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <select
                aria-label="Filter submissions by status"
                value={values.status}
                onChange={(e) => setValues({ status: e.target.value, page: '1' })}
                className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs bg-white"
              >
                <option value="">All statuses</option>
                <option value="pending">Pending</option>
                <option value="approved">Approved</option>
                <option value="rejected">Rejected</option>
                <option value="superseded">Superseded</option>
              </select>
              <input
                type="text"
                value={values.city}
                onChange={(e) => setValues({ city: e.target.value, page: '1' })}
                placeholder="Filter by city"
                className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs bg-white"
              />
            </div>
            {(submissionsQuery.data?.items || []).some((r: any) => r.status === 'approved' && !r.applied_at) && (
            <Button
              variant="primary"
              size="sm"
              onClick={async () => {
                try {
                  const res = await adminApi.getCostApplyPreview();
                  if (!res.items?.length) {
                    setToast({ type: 'error', msg: 'No approved unapplied rates to apply.' });
                    return;
                  }
                  setApplyPreview(res.items);
                } catch (err: any) {
                  setToast({ type: 'error', msg: err?.message || 'Could not load apply preview.' });
                }
              }}
            >
              Apply approved rates
            </Button>
            )}
          </div>

          <AdminStateGate query={submissionsQuery} skeletonRows={4}>
            {(data) => (
              <DataTable
                columns={[
                  {
                    key: 'contractor_name',
                    header: 'Contractor',
                    render: (r: any) => (
                      <div className="flex items-center gap-1.5">
                        <span className="font-semibold text-ink-900">{String(r.contractor_name || 'Contractor')}</span>
                        {r.contractor_verified && (
                          <BadgeCheck className="h-3.5 w-3.5 text-[var(--primary)] shrink-0" aria-label="Verified" />
                        )}
                      </div>
                    ),
                  },
                  {
                    key: 'item_label',
                    header: 'Item',
                    render: (r: any) => (
                      <div>
                        <p className="font-medium text-ink-900">{String(r.item_label || r.item_key)}</p>
                        <p className="text-[10px] text-[var(--text-2)] capitalize">
                          {String(r.unit)}
                        </p>
                      </div>
                    ),
                  },
                  {
                    key: 'city',
                    header: 'City / Date',
                    render: (r: any) => (
                      <div className="text-xs">
                        <p>{String(r.city)}</p>
                        <p className="text-[10px] font-mono text-[var(--text-2)]">{String(r.effective_from || '')}</p>
                      </div>
                    ),
                  },
                  {
                    key: 'current_rate_pkr',
                    header: 'Current',
                    align: 'right',
                    render: (r: any) => (
                      <span className="font-mono text-xs text-[var(--text-2)]">
                        {r.current_rate_pkr != null ? `PKR ${formatNumber(Number(r.current_rate_pkr))}` : 'No rate yet'}
                        {r.current_rate_pkr != null && String(r.current_city || '').toLowerCase() !== String(r.city || '').toLowerCase() && (
                          <span className="block text-[11px]">{String(r.current_city)}</span>
                        )}
                      </span>
                    ),
                  },
                  {
                    key: 'rate_pkr',
                    header: 'Submitted',
                    align: 'right',
                    render: (r: any) => (
                      <span className="font-mono text-xs font-semibold text-ink-900">
                        PKR {formatNumber(Number(r.rate_pkr))}
                      </span>
                    ),
                  },
                  {
                    key: 'diff_pct',
                    header: '% Diff',
                    align: 'right',
                    render: (r: any) => {
                      if (r.diff_pct === null || r.diff_pct === undefined) return <span className="text-xs">—</span>;
                      const d = Number(r.diff_pct);
                      return (
                        <span
                          className={`font-mono text-xs font-semibold ${
                            r.flagged ? 'text-[var(--warning)] bg-amber-50 px-1.5 py-0.5 rounded' : 'text-[var(--text-2)]'
                          }`}
                        >
                          {d > 0 ? `+${d}%` : `${d}%`}
                        </span>
                      );
                    },
                  },
                  {
                    key: 'notes',
                    header: 'Notes',
                    render: (r: any) => (
                      <span className="text-[11px] text-[var(--text-2)] max-w-[160px] block truncate" title={String(r.notes || '')}>
                        {String(r.notes || '—')}
                      </span>
                    ),
                  },
                  {
                    key: 'status',
                    header: 'Status',
                    render: (r: any) => (
                      <Badge
                        tone={
                          r.status === 'approved'
                            ? 'success'
                            : r.status === 'rejected'
                            ? 'danger'
                            : r.status === 'pending'
                            ? 'warning'
                            : 'neutral'
                        }
                      >
                        {String(r.status)}
                      </Badge>
                    ),
                  },
                  {
                    key: 'actions',
                    header: 'Actions',
                    align: 'right',
                    render: (r: any) =>
                      r.status === 'pending' ? (
                        <div className="flex items-center justify-end gap-1.5">
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={(e) => {
                              e.stopPropagation();
                              setDecideSub({ row: r, decision: 'approve' });
                            }}
                          >
                            Approve
                          </Button>
                          <Button
                            variant="danger"
                            size="sm"
                            onClick={(e) => {
                              e.stopPropagation();
                              setDecideSub({ row: r, decision: 'reject' });
                            }}
                          >
                            Reject
                          </Button>
                        </div>
                      ) : (
                        r.status === 'approved' && r.applied_at ? (
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={(e) => {
                              e.stopPropagation();
                              setDecideSub({ row: r, decision: 'withdraw' });
                            }}
                          >
                            Take out of use
                          </Button>
                        ) : (
                          <span className="text-[11px] text-[var(--text-2)]">—</span>
                        )
                      ),
                  },
                ]}
                rows={data.items}
                rowKey={(r: any) => String(r.id)}
                page={data.page}
                pageSize={data.page_size}
                total={data.total}
                onPageChange={(p) => setValues({ page: String(p) }, false)}
                emptyText="No contractor price submissions yet."
              />
            )}
          </AdminStateGate>
        </div>
      )}

      {values.tab === 'market' && <MarketRatesTab onMessage={setToast} />}

      {values.tab === 'factors' && (
        <AdminStateGate query={factorsQuery} skeletonRows={3}>
          {(data) => (
            <DataTable
              columns={[
                { key: 'element', header: 'Element', render: (r: any) => <span className="font-semibold">{String(r.element || r.name || r.id)}</span> },
                { key: 'trade', header: 'Trade', render: (r: any) => <span className="text-xs capitalize">{String(r.trade || '—')}</span> },
                { key: 'coefficient', header: 'Coefficient', render: (r: any) => <span className="font-mono">{String(r.coefficient ?? r.value)} {String(r.unit || '')}</span> },
                { key: 'status_label', header: 'Status', render: (r: any) => <StatusBadge status={String(r.status_label || 'Unverified')} /> },
              ]}
              rows={data.items}
              rowKey={(r: any) => String(r.id)}
            />
          )}
        </AdminStateGate>
      )}

      {values.tab === 'allowances' && (
        <div className="space-y-3">
          <p className="text-xs text-[var(--warning)] font-medium">
            Front works allowances are labelled engineering default, unverified — replace with a contractor quote.
          </p>
          <AdminStateGate query={allowancesQuery} skeletonRows={3}>
            {(data) => (
              <DataTable
                columns={[
                  { key: 'id', header: 'Allowance Item', render: (r: any) => <span className="font-mono font-semibold">{String(r.id)}</span> },
                  {
                    key: 'rate_pkr',
                    header: 'Allowance (PKR)',
                    align: 'right',
                    render: (r: any) => {
                      const amt = Array.isArray(r.rate_pkr) ? r.rate_pkr[0] : r.rate_pkr;
                      const unit = Array.isArray(r.rate_pkr) ? r.rate_pkr[1] : '';
                      return <span className="font-mono">PKR {formatNumber(Number(amt))} {unit}</span>;
                    },
                  },
                  { key: 'status_label', header: 'Status', render: (r: any) => <span className="text-xs text-[var(--warning)]">{String(r.status_label || 'engineering default, unverified')}</span> },
                ]}
                rows={data.items}
                rowKey={(r: any) => String(r.id)}
              />
            )}
          </AdminStateGate>
        </div>
      )}

      {values.tab === 'cities' && (
        <AdminStateGate query={citiesQuery} skeletonRows={3}>
          {(data) => (
            <DataTable
              columns={[
                { key: 'city', header: 'City', render: (r: any) => <span className="font-semibold">{String(r.city)}</span> },
                { key: 'rates', header: 'Rates Count', align: 'right', render: (r: any) => <span className="font-mono">{formatNumber(r.rates)}</span> },
                {
                  key: 'multiplier',
                  header: 'Multiplier',
                  align: 'right',
                  render: (r: any) => (
                    <span className="font-mono">{r.multiplier !== null && r.multiplier !== undefined ? `${r.multiplier}x` : '—'}</span>
                  ),
                },
              ]}
              rows={data.items}
              rowKey={(r: any) => String(r.city || r.id)}
            />
          )}
        </AdminStateGate>
      )}

      <DetailDrawer
        open={!!detail}
        onClose={() => setDetail(null)}
        title={detail?.item || 'Rate Detail'}
        subtitle={detail?.source_doc || 'Engineering default, unverified'}
      >
        {detail && Array.isArray(detail.history) && (
          <LineChart
            labels={detail.history.map((h: any) => String(h.date))}
            series={[{ name: 'PKR Rate', color: '#0F766E', values: detail.history.map((h: any) => Number(h.rate_pkr)) }]}
          />
        )}
      </DetailDrawer>

      {/* Bulk CSV Modal */}
      <ConfirmActionModal
        open={bulkCsvText !== null}
        onClose={() => setBulkCsvText(null)}
        title="Submit Bulk Cost CSV"
        description="Expected columns: cost_id,rate_pkr,effective_date,source_type,source_ref,source_date"
        confirmLabel="Validate & Submit"
        onConfirm={async (reason) => {
          if (!bulkCsvText) return;
          try {
            const res = await adminApi.bulkUploadCosts(bulkCsvText, reason);
            setBulkResult(res.rows || []);
            if (res.pending_change_id) setPendingId(res.pending_change_id);
            setToast({ type: 'success', msg: 'Waiting for a second administrator.' });
          } catch (err: any) {
            setToast({ type: 'error', msg: err?.message || 'CSV validation failed.' });
            throw err;
          }
        }}
      />

      {/* Propose Rate Modal */}
      <ConfirmActionModal
        open={!!proposeCost}
        onClose={() => setProposeCost(null)}
        title={`Propose cost change${proposeCost?.item ? `: ${proposeCost.item}` : ''}`}
        description="Requires approval by a second Data Steward before publishing."
        confirmLabel="Submit for Approval"
        extraContent={
          proposeCost && (
            <div className="space-y-2.5 text-xs">
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="number"
                  value={proposeCost.value}
                  onChange={(e) => setProposeCost({ ...proposeCost, value: Number(e.target.value) })}
                  placeholder="New PKR rate"
                  className="h-9 px-2.5 rounded-[6px] border border-[var(--border)]"
                />
                <input
                  type="text"
                  value={proposeCost.city}
                  onChange={(e) => setProposeCost({ ...proposeCost, city: e.target.value })}
                  placeholder="City"
                  className="h-9 px-2.5 rounded-[6px] border border-[var(--border)]"
                />
              </div>
              <select
                value={proposeCost.source_type}
                onChange={(e) => setProposeCost({ ...proposeCost, source_type: e.target.value })}
                className="w-full h-9 px-2.5 rounded-[6px] border border-[var(--border)] bg-white"
              >
                <option value="document">document</option>
                <option value="url">url</option>
                <option value="quotation">quotation</option>
              </select>
              <input
                type="text"
                value={proposeCost.source_ref}
                onChange={(e) => setProposeCost({ ...proposeCost, source_ref: e.target.value })}
                placeholder="Source document / URL / quotation reference"
                className="w-full h-9 px-2.5 rounded-[6px] border border-[var(--border)]"
              />
              {proposeCost.id && (
                <div className="flex items-center justify-between">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={async () => {
                      const res = await adminApi.getCostImpact(proposeCost.id, Number(proposeCost.value));
                      setImpact(res);
                    }}
                  >
                    Preview 5M / 10M / 1K Impact
                  </Button>
                  {impact && (
                    <span className="text-[11px] font-mono text-ink-700">
                      Δ5M: {String(impact.delta_5m ?? '—')}
                    </span>
                  )}
                </div>
              )}
            </div>
          )
        }
        onConfirm={async (reason) => {
          if (!proposeCost) return;
          const res = await adminApi.proposeCost({
            id: proposeCost.id,
            value: proposeCost.value,
            city: proposeCost.city,
            effective_date: proposeCost.effective_date,
            source: {
              type: proposeCost.source_type,
              ref: proposeCost.source_ref,
              date: proposeCost.effective_date,
            },
            reason,
          });
          setPendingId(res.pending_change_id);
          setToast({ type: 'success', msg: 'Waiting for a second administrator.' });
        }}
      />

      <ConfirmActionModal
        open={!!decideSub}
        onClose={() => setDecideSub(null)}
        title={decideSub?.decision === 'approve' ? 'Approve this price and use it' : decideSub?.decision === 'withdraw' ? 'Take this price out of use' : 'Reject this price'}
        description={
          decideSub
            ? `${decideSub.row.contractor_name || 'Contractor'}: PKR ${formatNumber(Number(decideSub.row.rate_pkr))} ${decideSub.row.unit || ''} for ${
                decideSub.row.item_label || decideSub.row.item_key
              } in ${decideSub.row.city}. ${
                decideSub.decision === 'approve'
                  ? `${decideSub.row.current_rate_pkr != null ? `It replaces PKR ${formatNumber(Number(decideSub.row.current_rate_pkr))}. ` : ''}Every estimate in ${decideSub.row.city} changes at once, new and saved.`
                  : decideSub.decision === 'withdraw'
                  ? 'Estimates go back to the sourced rate.'
                  : 'Estimates do not change. The contractor sees your reason.'
              }`
            : ''
        }
        confirmLabel={decideSub?.decision === 'approve' ? 'Approve and use' : decideSub?.decision === 'withdraw' ? 'Take out of use' : 'Reject'}
        destructive={decideSub?.decision !== 'approve'}
        onConfirm={async (reason) => {
          if (!decideSub) return;
          const { row, decision } = decideSub;
          if (decision === 'withdraw') {
            await adminApi.withdrawCostSubmission(String(row.id), reason);
            setToast({ type: 'success', msg: 'The price is out of use.' });
          } else {
            const res = await adminApi.decideCostSubmission({ id: String(row.id), decision, reason });
            const moved = res.sample_before_pkr && res.sample_after_pkr && res.sample_before_pkr !== res.sample_after_pkr;
            setToast({
              type: 'success',
              msg:
                decision === 'reject'
                  ? 'Price rejected.'
                  : `Price in use in ${row.city}.${moved ? ` A 5 marla sample house goes from PKR ${formatNumber(Number(res.sample_before_pkr))} to PKR ${formatNumber(Number(res.sample_after_pkr))}.` : ''}`,
            });
          }
          ratesQuery.refetch();
          submissionsQuery.refetch();
        }}
      />

      <ConfirmActionModal
        open={!!applyPreview}
        onClose={() => setApplyPreview(null)}
        title="Apply approved contractor rates"
        description="Review the cost configuration diff below. Applying updates the published knowledge overlay and logs an audit entry."
        confirmLabel="Apply rates"
        extraContent={
          applyPreview && (
            <div className="max-h-56 overflow-y-auto border border-[var(--border)] rounded-lg divide-y divide-[var(--border)] text-xs">
              {applyPreview.map((c) => (
                <div key={String(c.id)} className="px-3 py-2 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <p className="font-semibold text-ink-900 truncate">{String(c.item_label)}</p>
                    <p className="text-[10px] text-[var(--text-2)]">
                      {String(c.city)} · {String(c.contractor_name)}
                    </p>
                  </div>
                  <div className="text-right font-mono shrink-0">
                    <span className="text-[var(--text-2)] line-through mr-1.5">
                      {c.old_rate_pkr != null ? `PKR ${formatNumber(Number(c.old_rate_pkr))}` : '—'}
                    </span>
                    <span className="font-semibold text-ink-900">PKR {formatNumber(Number(c.new_rate_pkr))}</span>
                  </div>
                </div>
              ))}
            </div>
          )
        }
        onConfirm={async (reason) => {
          const res = await adminApi.applyApprovedCosts(reason);
          setToast({ type: 'success', msg: `Applied ${res.applied} approved rate(s) to cost configuration.` });
          submissionsQuery.refetch();
          ratesQuery.refetch();
        }}
      />
    </div>
  );
};

export const AdminCostsPage: React.FC = () => (
  <RequireScope scope="data_steward">
    <AdminCostsContent />
  </RequireScope>
);
