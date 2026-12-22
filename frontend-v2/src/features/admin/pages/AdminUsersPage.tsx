import React, { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { LogOut, RotateCcw, ShieldBan, UserCog } from 'lucide-react';
import { Button, Toast } from '../../../design-system';
import { adminApi, type AdminUserItem } from '../adminApi';
import { useAdminQuery, useUrlQueryState } from '../useAdminQuery';
import { RequireScope } from '../scopes';
import { hasScope, useAdminScopes } from '../scopeUtils';
import { AdminPageHeader } from '../components/AdminPageHeader';
import { AdminStateGate } from '../components/NotEnabledState';
import { DataTable, type DataTableColumn } from '../components/DataTable';
import { FilterBar, type FilterChip } from '../components/FilterBar';
import { StatusBadge } from '../components/StatusBadge';
import { ConfirmActionModal } from '../components/ConfirmActionModal';
import { PendingApprovalBanner } from '../components/PendingApprovalBanner';
import { formatKarachiTime, formatNumber, formatRelativeTime, maskEmail } from '../components/formatters';

const DEFAULT_FILTERS = {
  q: '',
  role: '',
  status: '',
  verified: '',
  from: '',
  to: '',
  sort: '',
  page: '1',
};

type UserActionModal =
  | { type: 'suspend'; user: AdminUserItem; duration: '24h' | '7d' | '30d' | 'indefinite' }
  | { type: 'unsuspend'; user: AdminUserItem }
  | { type: 'logout'; user: AdminUserItem }
  | { type: 'resetQuota'; user: AdminUserItem }
  | { type: 'role'; user: AdminUserItem; nextRole: string }
  | { type: 'bulkLogout'; userIds: string[] };

const AdminUsersContent: React.FC = () => {
  const navigate = useNavigate();
  const myScopes = useAdminScopes();
  const isSuperAdmin = hasScope(myScopes, 'super_admin');

  const { values, setValues, resetAll } = useUrlQueryState(DEFAULT_FILTERS);
  const pageNum = Math.max(1, Number(values.page) || 1);
  const pageSize = 25;

  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [modal, setModal] = useState<UserActionModal | null>(null);
  const [pendingId, setPendingId] = useState<string | number | null>(null);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const query = useAdminQuery(
    () =>
      adminApi.getUsers({
        q: values.q,
        role: values.role,
        status: values.status,
        verified: values.verified,
        from: values.from,
        to: values.to,
        sort: values.sort,
        page: pageNum,
        page_size: pageSize,
      }),
    '/api/admin/users',
    [values.q, values.role, values.status, values.verified, values.from, values.to, values.sort, pageNum]
  );

  const chips: FilterChip[] = useMemo(() => {
    const out: FilterChip[] = [];
    if (values.role) out.push({ key: 'role', label: `Role: ${values.role}`, onRemove: () => setValues({ role: '' }) });
    if (values.status) out.push({ key: 'status', label: `Status: ${values.status}`, onRemove: () => setValues({ status: '' }) });
    if (values.verified) out.push({ key: 'verified', label: `Verified: ${values.verified}`, onRemove: () => setValues({ verified: '' }) });
    return out;
  }, [values.role, values.status, values.verified, setValues]);

  const columns: DataTableColumn<AdminUserItem>[] = [
    {
      key: 'name',
      header: 'User',
      sortable: true,
      exportValue: (u) => `${u.name || 'User'} (${u.email_masked || maskEmail(u.email)})`,
      render: (u) => (
        <div className="space-y-0.5">
          <p className="font-semibold text-ink-900">{u.name || '—'}</p>
          <p className="font-mono text-[11px] text-[var(--text-2)]">{u.email_masked || maskEmail(u.email)}</p>
        </div>
      ),
    },
    {
      key: 'role',
      header: 'Role',
      sortable: true,
      exportValue: (u) => u.role,
      render: (u) => (
        <div className="flex items-center gap-1.5">
          <span className="capitalize text-xs font-medium text-ink-900">{u.role}</span>
          {u.verified && ['architect', 'contractor', 'provider'].includes(u.role) && (
            <StatusBadge status="Verified" />
          )}
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      exportValue: (u) => (u.suspended ? 'Suspended' : u.status || 'Active'),
      render: (u) => (
        <StatusBadge
          status={u.suspended ? 'Suspended' : u.status === 'pending_email' ? 'Queued' : 'Active'}
        />
      ),
    },
    {
      key: 'created_at',
      header: 'Joined',
      sortable: true,
      exportValue: (u) => formatKarachiTime(u.created_at),
      render: (u) => (
        <span className="text-xs text-[var(--text-2)]" title={formatKarachiTime(u.created_at)}>
          {formatRelativeTime(u.created_at)}
        </span>
      ),
    },
    {
      key: 'last_seen_at',
      header: 'Last Seen',
      sortable: true,
      exportValue: (u) => formatKarachiTime(u.last_seen_at),
      render: (u) => (
        <span className="text-xs text-[var(--text-2)]" title={formatKarachiTime(u.last_seen_at)}>
          {formatRelativeTime(u.last_seen_at)}
        </span>
      ),
    },
    {
      key: 'projects',
      header: 'Projects',
      align: 'right',
      exportValue: (u) => u.projects,
      render: (u) => <span className="font-mono text-xs">{formatNumber(u.projects)}</span>,
    },
    {
      key: 'designs_today',
      header: 'Today / Limit',
      align: 'right',
      exportValue: (u) => `${u.designs_today}/${u.daily_limit ?? '—'}`,
      render: (u) => (
        <span className="font-mono text-xs">
          {formatNumber(u.designs_today)} / {u.daily_limit ?? '—'}
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      align: 'right',
      render: (u) => (
        <div className="inline-flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
          <button
            type="button"
            title="Change role"
            aria-label={`Change role for ${u.name || u.email}`}
            onClick={() => setModal({ type: 'role', user: u, nextRole: u.role })}
            className="p-1.5 rounded-[6px] hover:bg-[#FAF8F5] text-ink-700 cursor-pointer"
          >
            <UserCog className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            title={u.suspended ? 'Unsuspend' : 'Suspend'}
            aria-label={u.suspended ? `Unsuspend ${u.name || u.email}` : `Suspend ${u.name || u.email}`}
            onClick={() =>
              setModal(
                u.suspended
                  ? { type: 'unsuspend', user: u }
                  : { type: 'suspend', user: u, duration: '7d' }
              )
            }
            className="p-1.5 rounded-[6px] hover:bg-[#FAF8F5] text-ink-700 cursor-pointer"
          >
            <ShieldBan className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            title="Force logout"
            aria-label={`Force logout ${u.name || u.email}`}
            onClick={() => setModal({ type: 'logout', user: u })}
            className="p-1.5 rounded-[6px] hover:bg-[#FAF8F5] text-ink-700 cursor-pointer"
          >
            <LogOut className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            title="Reset today's quota"
            aria-label={`Reset quota for ${u.name || u.email}`}
            onClick={() => setModal({ type: 'resetQuota', user: u })}
            className="p-1.5 rounded-[6px] hover:bg-[#FAF8F5] text-ink-700 cursor-pointer"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6 max-w-[1440px] mx-auto animate-fade-rise">
      {toast && <Toast tone={toast.type === 'error' ? 'danger' : 'success'} title={toast.msg} onDismiss={() => setToast(null)} />}

      <AdminPageHeader
        title="User Management"
        purpose="Search accounts, review activity, manage non-admin roles, quotas, and suspensions."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Users' }]}
      />

      <PendingApprovalBanner pendingChangeId={pendingId} onDismiss={() => setPendingId(null)} />

      <FilterBar
        search={values.q}
        onSearchChange={(q) => setValues({ q })}
        searchPlaceholder="Search name or email..."
        dateFrom={values.from}
        dateTo={values.to}
        onDateRangeChange={(from, to) => setValues({ from, to })}
        chips={chips}
        onClearAll={resetAll}
      >
        <select
          value={values.role}
          onChange={(e) => setValues({ role: e.target.value })}
          className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs bg-white"
        >
          <option value="">All roles</option>
          <option value="homeowner">Homeowner</option>
          <option value="architect">Architect</option>
          <option value="contractor">Contractor</option>
          <option value="provider">Provider</option>
          <option value="admin">Admin</option>
        </select>
        <select
          value={values.status}
          onChange={(e) => setValues({ status: e.target.value })}
          className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs bg-white"
        >
          <option value="">All statuses</option>
          <option value="active">Active</option>
          <option value="suspended">Suspended</option>
          <option value="pending_email">Pending email</option>
        </select>
        <select
          value={values.verified}
          onChange={(e) => setValues({ verified: e.target.value })}
          className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs bg-white"
        >
          <option value="">Any verification</option>
          <option value="true">Verified</option>
          <option value="false">Unverified</option>
        </select>
      </FilterBar>

      <AdminStateGate query={query} skeletonRows={5}>
        {(data) => (
          <DataTable
            columns={columns}
            rows={data.items}
            rowKey={(u) => String(u.id)}
            page={data.page}
            pageSize={data.page_size}
            total={data.total}
            sort={values.sort}
            onSortChange={(sort) => setValues({ sort })}
            onPageChange={(p) => setValues({ page: String(p) }, false)}
            onRowClick={(u) => navigate(`/admin/users/${u.id}`)}
            selectable
            selectedKeys={selectedIds}
            onSelectionChange={setSelectedIds}
            bulkActions={
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setModal({ type: 'bulkLogout', userIds: selectedIds })}
              >
                Force logout selected
              </Button>
            }
            exportFilename="archicraft-users.csv"
            emptyText="No users match your filters."
          />
        )}
      </AdminStateGate>

      <ConfirmActionModal
        open={!!modal}
        onClose={() => setModal(null)}
        title={
          modal?.type === 'suspend'
            ? `Suspend ${modal.user.email}`
            : modal?.type === 'unsuspend'
              ? `Unsuspend ${modal.user.email}`
              : modal?.type === 'logout'
                ? `Force logout ${modal.user.email}`
                : modal?.type === 'resetQuota'
                  ? `Reset today's quota for ${modal.user.email}`
                  : modal?.type === 'role'
                    ? `Change role for ${modal.user.email}`
                    : modal?.type === 'bulkLogout'
                      ? `Force logout ${modal.userIds.length} selected users`
                      : ''
        }
        description="Review the impact and provide an audit reason."
        consequence={
          modal?.type === 'suspend'
            ? 'Revokes all active sessions immediately and blocks sign-in for the selected duration.'
            : modal?.type === 'role' && modal.nextRole === 'admin'
              ? 'Granting the admin role requires Super Admin permission and second-admin approval.'
              : undefined
        }
        confirmLabel={
          modal?.type === 'suspend'
            ? 'Suspend Account'
            : modal?.type === 'unsuspend'
              ? 'Unsuspend Account'
              : modal?.type === 'logout' || modal?.type === 'bulkLogout'
                ? 'Force Logout'
                : modal?.type === 'resetQuota'
                  ? 'Reset Quota'
                  : 'Update Role'
        }
        destructive={modal?.type === 'suspend'}
        requiredConfirmText={modal?.type === 'suspend' ? modal.user.email : undefined}
        notifyOption={
          modal?.type === 'suspend' || modal?.type === 'unsuspend' || modal?.type === 'role'
            ? {
                label: 'Notify user by email/in-app notice',
                defaultMessage:
                  modal.type === 'suspend'
                    ? 'Your ArchiCraft AI account has been temporarily suspended by an administrator.'
                    : 'Your ArchiCraft AI account status has been updated by an administrator.',
              }
            : undefined
        }
        extraContent={
          modal?.type === 'suspend' ? (
            <div className="space-y-1">
              <label htmlFor="suspend-duration" className="text-xs font-semibold text-ink-900">
                Suspension duration
              </label>
              <select
                id="suspend-duration"
                value={modal.duration}
                onChange={(e) =>
                  setModal({ ...modal, duration: e.target.value as '24h' | '7d' | '30d' | 'indefinite' })
                }
                className="w-full h-9 px-3 rounded-[6px] border border-[var(--border)] text-xs bg-white"
              >
                <option value="24h">24 hours</option>
                <option value="7d">7 days</option>
                <option value="30d">30 days</option>
                <option value="indefinite">Indefinite</option>
              </select>
            </div>
          ) : modal?.type === 'role' ? (
            <div className="space-y-1">
              <label htmlFor="next-role-select" className="text-xs font-semibold text-ink-900">
                New role
              </label>
              <select
                id="next-role-select"
                value={modal.nextRole}
                onChange={(e) => setModal({ ...modal, nextRole: e.target.value })}
                className="w-full h-9 px-3 rounded-[6px] border border-[var(--border)] text-xs bg-white"
              >
                <option value="homeowner">Homeowner</option>
                <option value="architect">Architect</option>
                <option value="contractor">Contractor</option>
                {isSuperAdmin && <option value="admin">Admin (two-person approval)</option>}
              </select>
            </div>
          ) : undefined
        }
        onConfirm={async (reason, notify) => {
          if (!modal) return;
          if (modal.type === 'suspend') {
            await adminApi.suspendUser(modal.user.id, true, modal.duration, reason, notify);
            setToast({ type: 'success', msg: 'User suspended.' });
          } else if (modal.type === 'unsuspend') {
            await adminApi.suspendUser(modal.user.id, false, 'indefinite', reason, notify);
            setToast({ type: 'success', msg: 'User unsuspended.' });
          } else if (modal.type === 'logout') {
            await adminApi.logoutUser(modal.user.id, reason);
            setToast({ type: 'success', msg: 'All user sessions revoked.' });
          } else if (modal.type === 'resetQuota') {
            await adminApi.resetUserQuota(modal.user.id, reason);
            setToast({ type: 'success', msg: 'Daily quota reset.' });
          } else if (modal.type === 'role') {
            const res = await adminApi.setUserRole(modal.user.id, modal.nextRole, reason, notify);
            if ('pending_change_id' in res) {
              setPendingId(res.pending_change_id);
              setToast({ type: 'success', msg: 'Submitted for second-admin approval.' });
            } else {
              setToast({ type: 'success', msg: 'Role updated.' });
            }
          } else if (modal.type === 'bulkLogout') {
            await Promise.all(modal.userIds.map((uid) => adminApi.logoutUser(uid, reason)));
            setSelectedIds([]);
            setToast({ type: 'success', msg: `Logged out ${modal.userIds.length} users.` });
          }
          await query.refetch();
        }}
      />
    </div>
  );
};

export const AdminUsersPage: React.FC = () => (
  <RequireScope scope="user_manager">
    <AdminUsersContent />
  </RequireScope>
);
