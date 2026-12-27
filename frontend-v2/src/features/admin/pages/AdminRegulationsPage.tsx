import React, { useState } from 'react';
import { Plus } from 'lucide-react';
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
import { DiffView } from '../components/DiffView';
import { ConfirmActionModal } from '../components/ConfirmActionModal';
import { PendingApprovalBanner } from '../components/PendingApprovalBanner';

const AdminRegulationsContent: React.FC = () => {
  const { values, setValues, resetAll } = useUrlQueryState({
    q: '',
    authority: '',
    topic: '',
    verified: '',
    page: '1',
  });
  const pageNum = Math.max(1, Number(values.page) || 1);

  const query = useAdminQuery(
    () =>
      adminApi.getRegulations({
        q: values.q,
        authority: values.authority,
        topic: values.topic,
        verified: values.verified,
        page: pageNum,
        page_size: 25,
      }),
    '/api/admin/regulations',
    [values.q, values.authority, values.topic, values.verified, pageNum]
  );

  const [detail, setDetail] = useState<Record<string, any> | null>(null);
  const [proposeRule, setProposeRule] = useState<Record<string, any> | null>(null);
  const [impact, setImpact] = useState<Record<string, any> | null>(null);
  const [pendingId, setPendingId] = useState<string | number | null>(null);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const openDetail = async (row: Record<string, any>) => {
    try {
      const full = await adminApi.getRegulation(row.id);
      setDetail(full);
    } catch {
      setDetail(row);
    }
  };

  const checkImpact = async () => {
    if (!proposeRule?.id || proposeRule.value === undefined) return;
    try {
      const res = await adminApi.getRegulationImpact(proposeRule.id, proposeRule.value);
      setImpact(res);
    } catch {
      setImpact(null);
    }
  };

  const columns: DataTableColumn<Record<string, any>>[] = [
    {
      key: 'authority',
      header: 'Authority',
      render: (r) => <span className="font-mono text-xs font-semibold text-ink-900">{String(r.authority)}</span>,
    },
    {
      key: 'topic',
      header: 'Rule / Topic',
      render: (r) => (
        <div>
          <p className="font-medium text-ink-900">{String(r.topic || r.parameter)}</p>
          <p className="text-[11px] text-[var(--text-2)]">{String(r.applies_to || '')}</p>
        </div>
      ),
    },
    {
      key: 'value',
      header: 'Value',
      render: (r) => (
        <span className="font-mono text-xs text-ink-900">
          {String(r.value ?? r.value_text ?? '—')} {String(r.unit || '')}
        </span>
      ),
    },
    {
      key: 'verified_quote',
      header: 'Verification',
      render: (r) => <StatusBadge status={r.verified_quote ? 'Verified' : 'Unverified'} />,
    },
    {
      key: 'source',
      header: 'Source',
      render: (r) => (
        <span className="text-xs text-[var(--text-2)] max-w-[220px] truncate block" title={String(r.source || '')}>
          {String(r.source || '—')} {r.page ? `p.${r.page}` : ''}
        </span>
      ),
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
            setProposeRule({
              id: r.id,
              topic: r.topic || r.parameter,
              value: r.value ?? '',
              unit: r.unit || '',
              applies_to: r.applies_to || 'All plots',
              effective_date: new Date().toISOString().slice(0, 10),
              citation_type: 'verified_quote',
              source_doc: r.source || '',
              page: String(r.page || ''),
              quote: '',
            });
          }}
        >
          Propose Change
        </Button>
      ),
    },
  ];

  return (
    <div className="space-y-6 max-w-[1440px] mx-auto animate-fade-rise">
      {toast && <Toast tone={toast.type === 'error' ? 'danger' : 'success'} title={toast.msg} onDismiss={() => setToast(null)} />}

      <AdminPageHeader
        title="Building Regulations"
        purpose="Browse municipal bylaw rules and propose versioned updates (two-person approval required)."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Building Regulations' }]}
        actions={
          <Button
            variant="primary"
            size="sm"
            leftIcon={<Plus className="h-3.5 w-3.5" />}
            onClick={() => {
              setImpact(null);
              setProposeRule({
                topic: '',
                value: '',
                unit: 'ft',
                applies_to: '5 Marla',
                effective_date: new Date().toISOString().slice(0, 10),
                citation_type: 'verified_quote',
                source_doc: '',
                page: '',
                quote: '',
              });
            }}
          >
            Propose New Rule
          </Button>
        }
      />

      <PendingApprovalBanner
        pendingChangeId={pendingId}
        message={pendingId ? 'Waiting for a second administrator to approve this regulation proposal.' : undefined}
        onDismiss={() => setPendingId(null)}
      />

      <FilterBar
        search={values.q}
        onSearchChange={(q) => setValues({ q })}
        searchPlaceholder="Search rule, topic, or source..."
        onClearAll={resetAll}
      >
        <select
          value={values.authority}
          onChange={(e) => setValues({ authority: e.target.value })}
          className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs bg-white"
        >
          <option value="">All authorities</option>
          <option value="LDA">LDA</option>
          <option value="CDA">CDA</option>
          <option value="RDA">RDA</option>
          <option value="DHA">DHA</option>
          <option value="Bahria">Bahria</option>
          <option value="SBCA">SBCA Karachi</option>
          <option value="DHA_KARACHI">DHA Karachi</option>
          <option value="FDA">FDA Faisalabad</option>
          <option value="DHA_MULTAN">DHA Multan</option>
          <option value="DHA_GUJRANWALA">DHA Gujranwala</option>
          <option value="DHA_QUETTA">DHA Quetta</option>
          <option value="PDA">PDA Peshawar</option>
          <option value="DHA_PESHAWAR">DHA Peshawar</option>
          <option value="QDA">QDA Quetta</option>
        </select>
        <select
          value={values.verified}
          onChange={(e) => setValues({ verified: e.target.value })}
          className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs bg-white"
        >
          <option value="">Verified + Engineering defaults</option>
          <option value="true">Verified quote only</option>
          <option value="false">Engineering default, unverified</option>
        </select>
      </FilterBar>

      <AdminStateGate query={query} skeletonRows={5}>
        {(data) => (
          <DataTable
            columns={columns}
            rows={data.items}
            rowKey={(r) => String(r.id)}
            page={data.page}
            pageSize={data.page_size}
            total={data.total}
            onPageChange={(p) => setValues({ page: String(p) }, false)}
            onRowClick={(r) => void openDetail(r)}
            exportFilename="archicraft-regulations.csv"
            emptyText="No building regulations match your filters."
          />
        )}
      </AdminStateGate>

      <DetailDrawer
        open={!!detail}
        onClose={() => setDetail(null)}
        title={detail ? `${detail.authority} · ${detail.topic || detail.parameter}` : 'Rule Detail'}
        subtitle={detail?.verified_quote ? 'Verified quote' : 'Engineering default, unverified'}
      >
        {detail && (
          <div className="space-y-4 text-xs">
            <Card padding="md" className="rounded-[8px] bg-[#FAF8F5]">
              <p className="text-[10px] font-semibold uppercase text-[var(--text-2)]">Exact Quoted Text</p>
              <p className="mt-1 text-ink-900 italic">
                {detail.quote || 'Engineering default, unverified — no exact bylaw quote attached.'}
              </p>
            </Card>
            {detail.history && <DiffView diff={detail.history} />}
          </div>
        )}
      </DetailDrawer>

      <ConfirmActionModal
        open={!!proposeRule}
        onClose={() => setProposeRule(null)}
        title={`Propose regulation change${proposeRule?.topic ? `: ${proposeRule.topic}` : ''}`}
        description="Every regulation change creates a new version and requires approval by a second Data Steward."
        confirmLabel="Submit for Approval"
        extraContent={
          proposeRule && (
            <div className="space-y-2.5 text-xs">
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="text"
                  value={proposeRule.value}
                  onChange={(e) => setProposeRule({ ...proposeRule, value: e.target.value })}
                  placeholder="New value"
                  className="h-9 px-2.5 rounded-[6px] border border-[var(--border)]"
                />
                <input
                  type="text"
                  value={proposeRule.unit}
                  onChange={(e) => setProposeRule({ ...proposeRule, unit: e.target.value })}
                  placeholder="Unit (e.g. ft, %)"
                  className="h-9 px-2.5 rounded-[6px] border border-[var(--border)]"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <select
                  value={proposeRule.citation_type}
                  onChange={(e) => setProposeRule({ ...proposeRule, citation_type: e.target.value })}
                  className="h-9 px-2.5 rounded-[6px] border border-[var(--border)] bg-white"
                >
                  <option value="verified_quote">verified_quote</option>
                  <option value="engineering_default">engineering_default</option>
                </select>
                <input
                  type="date"
                  value={proposeRule.effective_date}
                  onChange={(e) => setProposeRule({ ...proposeRule, effective_date: e.target.value })}
                  className="h-9 px-2.5 rounded-[6px] border border-[var(--border)]"
                />
              </div>
              {proposeRule.citation_type === 'verified_quote' && (
                <>
                  <div className="grid grid-cols-3 gap-2">
                    <input
                      type="text"
                      value={proposeRule.source_doc}
                      onChange={(e) => setProposeRule({ ...proposeRule, source_doc: e.target.value })}
                      placeholder="Source document"
                      className="col-span-2 h-9 px-2.5 rounded-[6px] border border-[var(--border)]"
                    />
                    <input
                      type="text"
                      value={proposeRule.page}
                      onChange={(e) => setProposeRule({ ...proposeRule, page: e.target.value })}
                      placeholder="Page"
                      className="h-9 px-2.5 rounded-[6px] border border-[var(--border)]"
                    />
                  </div>
                  <textarea
                    rows={2}
                    value={proposeRule.quote}
                    onChange={(e) => setProposeRule({ ...proposeRule, quote: e.target.value })}
                    placeholder="Exact quote from source (required for verified_quote)..."
                    className="w-full p-2 rounded-[6px] border border-[var(--border)]"
                  />
                </>
              )}
              {proposeRule.id && (
                <div className="flex items-center justify-between">
                  <Button variant="secondary" size="sm" onClick={() => void checkImpact()}>
                    Preview Impact
                  </Button>
                  {impact && (
                    <span className="text-[11px] font-mono text-ink-700">
                      Affected checks: {String(impact.affected_count ?? 0)}
                    </span>
                  )}
                </div>
              )}
            </div>
          )
        }
        onConfirm={async (reason) => {
          if (!proposeRule) return;
          const res = await adminApi.proposeRegulation({
            id: proposeRule.id,
            value: proposeRule.value,
            unit: proposeRule.unit,
            applies_to: proposeRule.applies_to,
            effective_date: proposeRule.effective_date,
            citation: {
              type: proposeRule.citation_type,
              source_doc: proposeRule.source_doc,
              page: proposeRule.page,
              quote: proposeRule.quote,
            },
            reason,
          });
          setPendingId(res.pending_change_id);
          setToast({ type: 'success', msg: 'Waiting for a second administrator.' });
        }}
      />
    </div>
  );
};

export const AdminRegulationsPage: React.FC = () => (
  <RequireScope scope="data_steward">
    <AdminRegulationsContent />
  </RequireScope>
);
