import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { RefreshCw, AlertCircle, CheckCircle2, Clock } from 'lucide-react';
import { Button, Card, Toast } from '../../../design-system';
import { useAuth } from '../../../auth/useAuth';
import { adminApi, type PendingChangeItem } from '../adminApi';
import { useAdminQuery } from '../useAdminQuery';
import { AdminPageHeader } from '../components/AdminPageHeader';
import { AdminStateGate, NotEnabledState } from '../components/NotEnabledState';
import { KpiCard } from '../components/KpiCard';
import { DonutChart, LineChart } from '../components/AdminCharts';
import { ConfirmActionModal } from '../components/ConfirmActionModal';
import { DiffView } from '../components/DiffView';
import { formatKarachiTime, formatNumber, formatRelativeTime, maskEmail } from '../components/formatters';

function getGreeting(): string {
  const h = new Date().getHours();
  if (h < 12) return 'Good morning';
  if (h < 17) return 'Good afternoon';
  return 'Good evening';
}

const ROLE_COLORS: Record<string, string> = {
  homeowner: '#0F766E',
  architect: '#1E293B',
  contractor: '#B45309',
  provider: '#64748B',
  admin: '#B4532A',
};

export const AdminDashboardPage: React.FC = () => {
  const { user } = useAuth();
  const [todayLabel] = useState(() =>
    new Date().toLocaleDateString('en-PK', {
      weekday: 'short',
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    })
  );

  const overviewQuery = useAdminQuery(() => adminApi.getOverview(), '/api/admin/overview', []);
  const pendingQuery = useAdminQuery(() => adminApi.getPendingChanges(), '/api/admin/pending-changes', []);
  const auditQuery = useAdminQuery(() => adminApi.getAudit({ page: 1, page_size: 10 }), '/api/admin/audit', []);

  const [pendingDecision, setPendingDecision] = useState<{
    item: PendingChangeItem;
    mode: 'approve' | 'reject';
  } | null>(null);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const handleRefreshAll = () => {
    void overviewQuery.refetch();
    void pendingQuery.refetch();
    void auditQuery.refetch();
  };

  return (
    <div className="space-y-6 max-w-[1440px] mx-auto animate-fade-rise">
      {toast && (
        <Toast
          tone={toast.type === 'error' ? 'danger' : 'success'}
          title={toast.msg}
          onDismiss={() => setToast(null)}
        />
      )}

      <AdminPageHeader
        title={`${getGreeting()}, ${user?.name || 'Administrator'}`}
        purpose={`Platform health and operational priorities · ${todayLabel}`}
        breadcrumbs={[{ label: 'Admin' }, { label: 'Dashboard' }]}
        actions={
          <div className="flex items-center gap-2">
            {overviewQuery.data && (() => {
              const ov = overviewQuery.data;
              const status = ov.system_status ?? (ov.system?.database_ok === false ? 'red' : ov.system?.maintenance_mode ? 'amber' : 'green');
              const reasonText = ov.system_status_reason ?? (ov.system?.maintenance_mode ? 'Maintenance mode enabled' : undefined);
              return (
                <span
                  className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold border ${
                    status === 'green'
                      ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                      : status === 'amber'
                        ? 'bg-amber-50 text-amber-800 border-amber-200'
                        : 'bg-rose-50 text-rose-800 border-rose-200'
                  }`}
                >
                  <span
                    className={`h-2 w-2 rounded-full ${
                      status === 'green'
                        ? 'bg-emerald-600'
                        : status === 'amber'
                          ? 'bg-amber-600'
                          : 'bg-rose-600'
                    }`}
                  />
                  {status === 'green'
                    ? 'All systems operational'
                    : reasonText || `Status: ${status}`}
                </span>
              );
            })()}
            <Button variant="secondary" size="sm" onClick={handleRefreshAll} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
              Refresh
            </Button>
          </div>
        }
      />

      {/* Overview KPIs + Charts */}
      <AdminStateGate query={overviewQuery} skeletonRows={3}>
        {(ov) => {
          const roleSlices = Object.entries(ov.users.by_role || {}).map(([role, count]) => ({
            label: role,
            value: count,
            color: ROLE_COLORS[role] || '#475569',
          }));

          return (
            <div className="space-y-6">
              <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-5 gap-3.5">
                <KpiCard
                  label="Total Users"
                  value={ov.users.total}
                  sublabel={`+${formatNumber(ov.users.new_7d)} in last 7d`}
                />
                <KpiCard label="Active Users (7d)" value={ov.users.active_7d} />
                <KpiCard
                  label="Designs Today"
                  value={ov.designs.today}
                  sparkline={ov.series_30d.slice(-14).map((d) => d.designs)}
                />
                <KpiCard
                  label="Pass Rate (30d)"
                  value={ov.designs.pass_rate_30d}
                  suffix="%"
                  decimals={1}
                  tone={ov.designs.pass_rate_30d !== null && ov.designs.pass_rate_30d >= 70 ? 'success' : 'warning'}
                />
                <KpiCard
                  label="Avg Generation"
                  value={ov.designs.avg_seconds_30d}
                  suffix="s"
                  decimals={1}
                />
              </div>

              {ov.queues && (
                <div className="grid grid-cols-2 md:grid-cols-5 gap-3.5">
                  <KpiCard
                    label="Open Verifications"
                    value={ov.queues.open_verifications}
                    tone={ov.queues.open_verifications && ov.queues.open_verifications > 0 ? 'warning' : 'default'}
                  />
                  <KpiCard
                    label="Open Complaints"
                    value={ov.queues.open_complaints}
                    tone={ov.queues.open_complaints && ov.queues.open_complaints > 0 ? 'warning' : 'default'}
                  />
                  <KpiCard
                    label="Reported Messages"
                    value={ov.queues.reported_messages}
                    tone={ov.queues.reported_messages && ov.queues.reported_messages > 0 ? 'danger' : 'default'}
                  />
                  <KpiCard
                    label="Pending Listings"
                    value={ov.queues.pending_listings ?? null}
                    tone={ov.queues.pending_listings && ov.queues.pending_listings > 0 ? 'warning' : 'default'}
                  />
                  <KpiCard
                    label="Pending Approvals / Quota"
                    value={ov.queues.pending_changes ?? ov.queues.jobs_queued ?? null}
                    sublabel={
                      ov.queues.quota_hits_today !== undefined
                        ? `${formatNumber(ov.queues.quota_hits_today)} quota hits today`
                        : ov.queues.jobs_failed_24h !== undefined
                          ? `${formatNumber(ov.queues.jobs_failed_24h)} failed in 24h`
                          : undefined
                    }
                    tone={ov.queues.jobs_failed_24h && ov.queues.jobs_failed_24h > 0 ? 'danger' : 'default'}
                  />
                </div>
              )}

              <div className="grid lg:grid-cols-3 gap-5">
                <Card padding="lg" className="lg:col-span-2 rounded-[12px] bg-white space-y-3">
                  <h2 className="text-sm font-bold text-ink-900">30-Day Designs vs PASS & Signups</h2>
                  <LineChart
                    labels={ov.series_30d.map((d) => d.day.slice(5))}
                    series={[
                      { name: 'Designs', color: '#0F766E', values: ov.series_30d.map((d) => d.designs) },
                      { name: 'PASS', color: '#15803D', values: ov.series_30d.map((d) => d.pass) },
                      { name: 'Signups', color: '#B45309', values: ov.series_30d.map((d) => d.signups) },
                    ]}
                  />
                </Card>

                <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
                  <h2 className="text-sm font-bold text-ink-900">Users by Role</h2>
                  {roleSlices.length === 0 ? (
                    <p className="text-xs text-[var(--text-2)]">No role breakdown available.</p>
                  ) : (
                    <DonutChart slices={roleSlices} />
                  )}
                </Card>
              </div>

              {/* Needs Attention Queue */}
              <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
                <h2 className="text-sm font-bold text-ink-900">Needs Attention</h2>
                {(() => {
                  const attentionList = ov.needs_attention ?? ov.attention ?? [];
                  if (attentionList.length === 0) {
                    return (
                      <div className="flex items-center gap-2 text-xs text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-[8px] p-3">
                        <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                        <span>No urgent operational items right now.</span>
                      </div>
                    );
                  }
                  return (
                    <div className="divide-y divide-[var(--border)]">
                      {attentionList.map((item, idx) => (
                        <Link
                          key={item.id || `${item.kind}-${idx}`}
                          to={item.link}
                          className="flex items-center justify-between gap-3 py-2.5 hover:bg-[#FAF8F5] px-2 rounded-[6px]"
                        >
                          <div className="flex items-center gap-2.5 text-xs">
                            <AlertCircle
                              className={`h-4 w-4 shrink-0 ${
                                item.severity === 'high'
                                  ? 'text-[var(--danger)]'
                                  : item.severity === 'medium'
                                    ? 'text-[var(--warning)]'
                                    : 'text-[var(--text-2)]'
                              }`}
                              aria-hidden="true"
                            />
                            <span className="font-medium text-ink-900">{item.label || item.title}</span>
                          </div>
                          <span className="font-mono text-xs font-semibold px-2 py-0.5 rounded bg-[#FAF8F5] border border-[var(--border)] text-ink-900">
                            {formatNumber(item.count)}
                          </span>
                        </Link>
                      ))}
                    </div>
                  );
                })()}
              </Card>
            </div>
          );
        }}
      </AdminStateGate>

      {/* Two-person approval queue */}
      <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Clock className="h-4 w-4 text-[var(--warning)]" aria-hidden="true" />
            <h2 className="text-sm font-bold text-ink-900">Awaiting Your Approval (Two-Person Rule)</h2>
          </div>
          <span className="text-[11px] text-[var(--text-2)]">You cannot approve changes you requested</span>
        </div>

        {pendingQuery.notEnabled ? (
          <NotEnabledState endpoint="/api/admin/pending-changes" onRetry={pendingQuery.refetch} />
        ) : pendingQuery.data ? (
          pendingQuery.data.items.length === 0 ? (
            <p className="text-xs text-[var(--text-2)]">No pending two-person approvals.</p>
          ) : (
            <div className="space-y-3">
              {pendingQuery.data.items.map((item) => {
                const isSelf = String(item.requested_by.id) === String(user?.id) || item.can_approve === false;
                return (
                  <div
                    key={String(item.id)}
                    className="p-3.5 rounded-[10px] border border-[var(--border)] bg-[#FAF8F5] space-y-2.5"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="space-y-0.5">
                        <p className="text-xs font-bold text-ink-900">{item.summary}</p>
                        <p className="text-[11px] text-[var(--text-2)]">
                          Requested by <span className="font-mono">{maskEmail(item.requested_by.email)}</span> ·{' '}
                          <span title={formatKarachiTime(item.requested_at)}>
                            {formatRelativeTime(item.requested_at)}
                          </span>{' '}
                          · Scope: <span className="font-mono">{item.required_scope}</span>
                        </p>
                        <p className="text-xs text-ink-700 pt-1">Reason: {item.reason}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        <Button
                          variant="primary"
                          size="sm"
                          disabled={isSelf}
                          title={isSelf ? 'A second administrator must approve this change' : undefined}
                          onClick={() => setPendingDecision({ item, mode: 'approve' })}
                        >
                          Approve
                        </Button>
                        <Button
                          variant="danger"
                          size="sm"
                          onClick={() => setPendingDecision({ item, mode: 'reject' })}
                        >
                          Reject
                        </Button>
                      </div>
                    </div>
                    {item.diff && <DiffView diff={item.diff} />}
                  </div>
                );
              })}
            </div>
          )
        ) : null}
      </Card>

      {/* Recent Admin Activity */}
      <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-bold text-ink-900">Recent Admin Activity</h2>
          <Link to="/admin/audit" className="text-xs font-semibold text-[var(--primary)] hover:underline">
            View full audit log →
          </Link>
        </div>
        {auditQuery.notEnabled ? (
          <NotEnabledState endpoint="/api/admin/audit" onRetry={auditQuery.refetch} />
        ) : auditQuery.data ? (
          auditQuery.data.items.length === 0 ? (
            <p className="text-xs text-[var(--text-2)]">No audit events recorded yet.</p>
          ) : (
            <div className="divide-y divide-[var(--border)] text-xs">
              {auditQuery.data.items.map((a) => (
                <div key={String(a.id)} className="py-2.5 flex flex-wrap items-center justify-between gap-2">
                  <div className="min-w-0">
                    <span className="font-mono font-semibold text-ink-900">{a.action_label || a.action}</span>{' '}
                    <span className="text-[var(--text-2)]">
                      on {a.target_type}:{a.target_id} by {maskEmail(a.actor?.email)}
                    </span>
                    {a.reason && <p className="text-[11px] text-[var(--text-2)] truncate">{a.reason}</p>}
                  </div>
                  <span className="font-mono text-[11px] text-[var(--text-2)]" title={formatKarachiTime(a.at)}>
                    {formatRelativeTime(a.at)}
                  </span>
                </div>
              ))}
            </div>
          )
        ) : null}
      </Card>

      <ConfirmActionModal
        open={!!pendingDecision}
        onClose={() => setPendingDecision(null)}
        title={pendingDecision?.mode === 'approve' ? 'Approve pending change' : 'Reject pending change'}
        description={pendingDecision?.item.summary || ''}
        consequence={
          pendingDecision?.mode === 'approve'
            ? 'Approving applies this change immediately and records your approval in the audit log.'
            : 'Rejecting discards this pending request without applying changes.'
        }
        confirmLabel={pendingDecision?.mode === 'approve' ? 'Approve & Apply' : 'Reject Request'}
        destructive={pendingDecision?.mode === 'reject'}
        onConfirm={async (reason) => {
          if (!pendingDecision) return;
          if (pendingDecision.mode === 'approve') {
            await adminApi.approvePendingChange(pendingDecision.item.id, reason);
            setToast({ type: 'success', msg: 'Pending change approved.' });
          } else {
            await adminApi.rejectPendingChange(pendingDecision.item.id, reason);
            setToast({ type: 'success', msg: 'Pending change rejected.' });
          }
          await pendingQuery.refetch();
        }}
      />
    </div>
  );
};
