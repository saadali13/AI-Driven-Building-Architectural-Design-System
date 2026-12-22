import React, { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { LogOut, RotateCcw, ShieldBan, UserX } from 'lucide-react';
import { Button, Card, Toast } from '../../../design-system';
import { adminApi } from '../adminApi';
import { useAdminQuery } from '../useAdminQuery';
import { RequireScope } from '../scopes';
import { hasScope, useAdminScopes } from '../scopeUtils';
import { AdminPageHeader } from '../components/AdminPageHeader';
import { AdminStateGate } from '../components/NotEnabledState';
import { StatusBadge } from '../components/StatusBadge';
import { BarChart } from '../components/AdminCharts';
import { Timeline } from '../components/Timeline';
import { ConfirmActionModal } from '../components/ConfirmActionModal';
import { PendingApprovalBanner } from '../components/PendingApprovalBanner';
import { formatKarachiTime, formatNumber, formatRelativeTime, maskIp } from '../components/formatters';

type DetailAction =
  | { type: 'suspend'; duration: '24h' | '7d' | '30d' | 'indefinite' }
  | { type: 'unsuspend' }
  | { type: 'logout' }
  | { type: 'resetQuota' }
  | { type: 'revokeSession'; sessionId: string }
  | { type: 'anonymise' };

const AdminUserDetailContent: React.FC = () => {
  const { id = '' } = useParams<{ id: string }>();
  const myScopes = useAdminScopes();
  const isSuperAdmin = hasScope(myScopes, 'super_admin');

  const query = useAdminQuery(() => adminApi.getUser(id), '/api/admin/user', [id]);
  const [action, setAction] = useState<DetailAction | null>(null);
  const [pendingId, setPendingId] = useState<string | number | null>(null);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  return (
    <div className="space-y-6 max-w-[1440px] mx-auto animate-fade-rise">
      {toast && <Toast tone={toast.type === 'error' ? 'danger' : 'success'} title={toast.msg} onDismiss={() => setToast(null)} />}

      <AdminPageHeader
        title={`User #${id}`}
        purpose="Full account profile, active sessions, projects, and audit history."
        breadcrumbs={[
          { label: 'Admin', to: '/admin' },
          { label: 'Users', to: '/admin/users' },
          { label: `#${id}` },
        ]}
      />

      <PendingApprovalBanner pendingChangeId={pendingId} onDismiss={() => setPendingId(null)} />

      <AdminStateGate query={query} skeletonRows={4}>
        {(data) => {
          const u = data.user;
          return (
            <div className="space-y-6">
              {/* Profile + Actions */}
              <Card padding="lg" className="rounded-[12px] bg-white space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-lg font-bold text-ink-900">{u.name || 'Unnamed User'}</h2>
                      <StatusBadge status={u.suspended ? 'Suspended' : 'Active'} />
                      <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-[#FAF8F5] border border-[var(--border)] capitalize">
                        {u.role}
                      </span>
                    </div>
                    <p className="font-mono text-xs text-ink-700">{u.email}</p>
                    <p className="text-[11px] text-[var(--text-2)]">
                      Joined {formatKarachiTime(u.created_at)} · Last seen {formatRelativeTime(u.last_seen_at)} ·{' '}
                      Designs today: <span className="font-mono">{u.designs_today}/{u.daily_limit ?? '—'}</span> ·{' '}
                      Total: <span className="font-mono">{formatNumber(u.designs_total)}</span>
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button
                      variant={u.suspended ? 'primary' : 'danger'}
                      size="sm"
                      leftIcon={<ShieldBan className="h-3.5 w-3.5" />}
                      onClick={() =>
                        setAction(u.suspended ? { type: 'unsuspend' } : { type: 'suspend', duration: '7d' })
                      }
                    >
                      {u.suspended ? 'Unsuspend' : 'Suspend'}
                    </Button>
                    <Button
                      variant="secondary"
                      size="sm"
                      leftIcon={<LogOut className="h-3.5 w-3.5" />}
                      onClick={() => setAction({ type: 'logout' })}
                    >
                      Force Logout
                    </Button>
                    <Button
                      variant="secondary"
                      size="sm"
                      leftIcon={<RotateCcw className="h-3.5 w-3.5" />}
                      onClick={() => setAction({ type: 'resetQuota' })}
                    >
                      Reset Quota
                    </Button>
                    {isSuperAdmin && (
                      <Button
                        variant="danger"
                        size="sm"
                        leftIcon={<UserX className="h-3.5 w-3.5" />}
                        onClick={() => setAction({ type: 'anonymise' })}
                      >
                        Anonymise Account
                      </Button>
                    )}
                  </div>
                </div>
              </Card>

              <div className="grid lg:grid-cols-2 gap-5">
                {/* 30-day usage */}
                <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
                  <h3 className="text-sm font-bold text-ink-900">30-Day Design Activity</h3>
                  {data.usage_30d.length === 0 ? (
                    <p className="text-xs text-[var(--text-2)]">No designs generated in the last 30 days.</p>
                  ) : (
                    <BarChart items={data.usage_30d.map((d) => ({ label: d.day, value: d.designs }))} />
                  )}
                </Card>

                {/* Status Timeline */}
                <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
                  <h3 className="text-sm font-bold text-ink-900">Account Timeline</h3>
                  <Timeline items={data.timeline || []} emptyText="No status events recorded." />
                </Card>
              </div>

              {/* Active Sessions */}
              <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
                <h3 className="text-sm font-bold text-ink-900">Active Sessions ({data.sessions?.length ?? 0})</h3>
                {!data.sessions || data.sessions.length === 0 ? (
                  <p className="text-xs text-[var(--text-2)]">No active sessions.</p>
                ) : (
                  <div className="divide-y divide-[var(--border)] text-xs">
                    {data.sessions.map((s) => (
                      <div key={s.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <p className="font-medium text-ink-900">
                            {s.device} · {s.browser}
                          </p>
                          <p className="text-[11px] font-mono text-[var(--text-2)]">
                            {maskIp(s.ip)} · Last active {formatRelativeTime(s.last_active_at)}
                          </p>
                        </div>
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => setAction({ type: 'revokeSession', sessionId: s.id })}
                        >
                          Revoke
                        </Button>
                      </div>
                    ))}
                  </div>
                )}
              </Card>

              {/* Projects & Audit */}
              <div className="grid lg:grid-cols-2 gap-5">
                <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
                  <h3 className="text-sm font-bold text-ink-900">Projects ({data.projects.length})</h3>
                  {data.projects.length === 0 ? (
                    <p className="text-xs text-[var(--text-2)]">No projects yet.</p>
                  ) : (
                    <div className="divide-y divide-[var(--border)] text-xs">
                      {data.projects.map((p) => (
                        <div key={p.root_id} className="py-2 flex items-center justify-between gap-2">
                          <div className="min-w-0">
                            <p className="font-medium text-ink-900 truncate">{p.title || p.root_id}</p>
                            <p className="text-[11px] text-[var(--text-2)]">
                              v{p.latest_version} · {formatRelativeTime(p.updated_at)}
                            </p>
                          </div>
                          <div className="flex items-center gap-1.5">
                            {p.deleted && <StatusBadge status="Hidden" />}
                            <StatusBadge status={p.status} />
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>

                <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-ink-900">Recent Admin History</h3>
                    <Link to={`/admin/audit?target_id=${encodeURIComponent(id)}`} className="text-xs font-semibold text-[var(--primary)] hover:underline">
                      View all →
                    </Link>
                  </div>
                  {data.recent_audit.length === 0 ? (
                    <p className="text-xs text-[var(--text-2)]">No admin actions recorded for this user.</p>
                  ) : (
                    <div className="divide-y divide-[var(--border)] text-xs">
                      {data.recent_audit.map((a) => (
                        <div key={String(a.id)} className="py-2 space-y-0.5">
                          <div className="flex justify-between gap-2">
                            <span className="font-mono font-semibold text-ink-900">{a.action}</span>
                            <span className="text-[11px] text-[var(--text-2)]">{formatRelativeTime(a.at)}</span>
                          </div>
                          <p className="text-[11px] text-[var(--text-2)]">{a.reason}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>
              </div>

              <ConfirmActionModal
                open={!!action}
                onClose={() => setAction(null)}
                title={
                  action?.type === 'suspend'
                    ? `Suspend ${u.email}`
                    : action?.type === 'unsuspend'
                      ? `Unsuspend ${u.email}`
                      : action?.type === 'logout'
                        ? `Force logout ${u.email}`
                        : action?.type === 'resetQuota'
                          ? `Reset today's quota for ${u.email}`
                          : action?.type === 'revokeSession'
                            ? 'Revoke session'
                            : action?.type === 'anonymise'
                              ? `Anonymise ${u.email}`
                              : ''
                }
                description="Confirm this administrative action and provide an audit reason."
                consequence={
                  action?.type === 'anonymise'
                    ? 'Submits a two-person approval request to anonymise this account after a 7-day grace period.'
                    : action?.type === 'suspend'
                      ? 'All active sessions are revoked and sign-in is blocked.'
                      : undefined
                }
                confirmLabel={action?.type === 'anonymise' ? 'Request Anonymisation' : 'Confirm'}
                destructive={action?.type === 'suspend' || action?.type === 'anonymise'}
                requiredConfirmText={
                  action?.type === 'suspend' || action?.type === 'anonymise' ? u.email : undefined
                }
                extraContent={
                  action?.type === 'suspend' ? (
                    <select
                      value={action.duration}
                      onChange={(e) =>
                        setAction({ type: 'suspend', duration: e.target.value as '24h' | '7d' | '30d' | 'indefinite' })
                      }
                      aria-label="Suspension duration"
                      className="w-full h-9 px-3 rounded-[6px] border border-[var(--border)] text-xs bg-white"
                    >
                      <option value="24h">24 hours</option>
                      <option value="7d">7 days</option>
                      <option value="30d">30 days</option>
                      <option value="indefinite">Indefinite</option>
                    </select>
                  ) : undefined
                }
                onConfirm={async (reason) => {
                  if (!action) return;
                  if (action.type === 'suspend') {
                    await adminApi.suspendUser(u.id, true, action.duration, reason);
                    setToast({ type: 'success', msg: 'Account suspended.' });
                  } else if (action.type === 'unsuspend') {
                    await adminApi.suspendUser(u.id, false, 'indefinite', reason);
                    setToast({ type: 'success', msg: 'Account unsuspended.' });
                  } else if (action.type === 'logout') {
                    await adminApi.logoutUser(u.id, reason);
                    setToast({ type: 'success', msg: 'All sessions revoked.' });
                  } else if (action.type === 'resetQuota') {
                    await adminApi.resetUserQuota(u.id, reason);
                    setToast({ type: 'success', msg: 'Quota reset.' });
                  } else if (action.type === 'revokeSession') {
                    await adminApi.revokeUserSession(u.id, action.sessionId, reason);
                    setToast({ type: 'success', msg: 'Session revoked.' });
                  } else if (action.type === 'anonymise') {
                    const res = await adminApi.anonymiseUser(u.id, reason);
                    setPendingId(res.pending_change_id);
                    setToast({ type: 'success', msg: 'Anonymisation submitted for second-admin approval.' });
                  }
                  await query.refetch();
                }}
              />
            </div>
          );
        }}
      </AdminStateGate>
    </div>
  );
};

export const AdminUserDetailPage: React.FC = () => (
  <RequireScope scope="user_manager">
    <AdminUserDetailContent />
  </RequireScope>
);
