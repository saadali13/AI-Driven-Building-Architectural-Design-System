import React, { useState } from 'react';
import { Check, Shield, X } from 'lucide-react';
import { Button, Card, Toast } from '../../../design-system';
import { adminApi, type AdminUserItem } from '../adminApi';
import { useAdminQuery } from '../useAdminQuery';
import { ALL_ADMIN_SCOPES, SCOPE_META, hasScope, useAdminScopes, type AdminScope } from '../scopeUtils';
import { AdminPageHeader } from '../components/AdminPageHeader';
import { AdminStateGate, NotEnabledState } from '../components/NotEnabledState';
import { ConfirmActionModal } from '../components/ConfirmActionModal';
import { PendingApprovalBanner } from '../components/PendingApprovalBanner';

export const AdminRolesPage: React.FC = () => {
  const myScopes = useAdminScopes();
  const canEditScopes = hasScope(myScopes, 'super_admin');

  const rolesQuery = useAdminQuery(() => adminApi.getRoles(), '/api/admin/roles', []);
  const adminsQuery = useAdminQuery(() => adminApi.getAdmins(), '/api/admin/admins', []);

  const [editingAdmin, setEditingAdmin] = useState<AdminUserItem | null>(null);
  const [draftScopes, setDraftScopes] = useState<AdminScope[]>([]);
  const [pendingId, setPendingId] = useState<string | number | null>(null);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const openScopeEditor = (admin: AdminUserItem) => {
    setEditingAdmin(admin);
    setDraftScopes(admin.scopes || []);
  };

  const toggleDraftScope = (scope: AdminScope) => {
    setDraftScopes((prev) => (prev.includes(scope) ? prev.filter((s) => s !== scope) : [...prev, scope]));
  };

  const grantingSuperAdmin =
    !!editingAdmin &&
    draftScopes.includes('super_admin') &&
    !(editingAdmin.scopes || []).includes('super_admin');

  return (
    <div className="space-y-6 max-w-[1440px] mx-auto animate-fade-rise">
      {toast && <Toast tone={toast.type === 'error' ? 'danger' : 'success'} title={toast.msg} onDismiss={() => setToast(null)} />}

      <AdminPageHeader
        title="Role Management"
        purpose="Inspect platform role capabilities and manage least-privilege administrator scopes."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Role Management' }]}
      />

      <PendingApprovalBanner
        pendingChangeId={pendingId}
        onDismiss={() => setPendingId(null)}
      />

      {/* Platform Roles Matrix */}
      <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
        <div>
          <h2 className="text-sm font-bold text-ink-900">Platform Roles Matrix (Read-Only)</h2>
          <p className="text-xs text-[var(--text-2)]">Documents server-enforced capabilities across all five platform roles.</p>
        </div>

        <AdminStateGate query={rolesQuery} skeletonRows={2}>
          {(data) => {
            const roleNames = Object.keys(data.platform_matrix.roles || {});
            return (
              <div className="overflow-x-auto rounded-[8px] border border-[var(--border)]">
                <table className="w-full text-xs">
                  <thead className="bg-[#FAF8F5] border-b border-[var(--border)] text-[var(--text-2)]">
                    <tr>
                      <th className="py-2.5 px-3 text-left font-semibold">Capability</th>
                      {roleNames.map((r) => (
                        <th key={r} className="py-2.5 px-3 text-center font-semibold capitalize">
                          {r}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {data.platform_matrix.capabilities.map((rawCap) => {
                      const capKey = typeof rawCap === 'string' ? rawCap : rawCap.key;
                      const capLabel = typeof rawCap === 'string' ? rawCap : rawCap.label;
                      return (
                        <tr key={capKey}>
                          <td className="py-2 px-3 font-medium text-ink-900">{capLabel}</td>
                          {roleNames.map((r) => {
                            const roleVal = data.platform_matrix.roles[r];
                            const allowed = Array.isArray(roleVal)
                              ? roleVal.includes(capKey)
                              : Boolean((roleVal as Record<string, unknown>)?.[capKey]);
                            return (
                              <td key={r} className="py-2 px-3 text-center">
                                {allowed ? (
                                  <Check className="h-4 w-4 text-[var(--success)] mx-auto" aria-label="Allowed" />
                                ) : (
                                  <X className="h-4 w-4 text-slate-300 mx-auto" aria-label="Not allowed" />
                                )}
                              </td>
                            );
                          })}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            );
          }}
        </AdminStateGate>
      </Card>

      {/* Admin Team */}
      <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-bold text-ink-900">Administrator Team</h2>
            <p className="text-xs text-[var(--text-2)]">
              {canEditScopes
                ? 'Granting Super Admin requires approval by a second Super Admin.'
                : 'Read-only view. Only a Super Admin can edit administrator scopes.'}
            </p>
          </div>
        </div>

        {adminsQuery.notEnabled ? (
          <NotEnabledState endpoint="/api/admin/admins" onRetry={adminsQuery.refetch} />
        ) : adminsQuery.data ? (
          <div className="divide-y divide-[var(--border)]">
            {adminsQuery.data.items.map((admin) => (
              <div key={String(admin.id)} className="py-3 flex flex-wrap items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <Shield className="h-4 w-4 text-[var(--primary)]" aria-hidden="true" />
                    <span className="text-xs font-bold text-ink-900">{admin.name || 'Administrator'}</span>
                    <span className="text-xs font-mono text-[var(--text-2)]">{admin.email}</span>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {(admin.scopes || []).length === 0 ? (
                      <span className="text-[11px] text-[var(--text-2)]">No scopes assigned</span>
                    ) : (
                      (admin.scopes || []).map((sc) => (
                        <span
                          key={sc}
                          className="px-2 py-0.5 rounded-full text-[11px] font-mono bg-[#E6F4F1] text-[var(--primary)]"
                        >
                          {sc}
                        </span>
                      ))
                    )}
                  </div>
                </div>
                {canEditScopes && (
                  <Button variant="secondary" size="sm" onClick={() => openScopeEditor(admin)}>
                    Edit scopes
                  </Button>
                )}
              </div>
            ))}
          </div>
        ) : null}
      </Card>

      {/* Scope Reference */}
      <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
        <h2 className="text-sm font-bold text-ink-900">Scope Reference</h2>
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-3">
          {ALL_ADMIN_SCOPES.map((sc) => {
            const meta = SCOPE_META[sc];
            const serverCount = rolesQuery.data?.scopes.find((s) => s.scope === sc)?.holders;
            return (
              <div key={sc} className="p-3.5 rounded-[10px] border border-[var(--border)] bg-[#FAF8F5] space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-ink-900">{meta.label}</span>
                  <span className="font-mono text-[11px] text-[var(--text-2)]">
                    {typeof serverCount === 'number' ? `${serverCount} holders` : sc}
                  </span>
                </div>
                <p className="text-xs text-[var(--text-2)]">{meta.description}</p>
                <p className="text-[11px] text-ink-700 pt-1">
                  <strong>Unlocks:</strong> {meta.unlocks.join(', ')}
                </p>
              </div>
            );
          })}
        </div>
      </Card>

      <ConfirmActionModal
        open={!!editingAdmin}
        onClose={() => setEditingAdmin(null)}
        title={`Edit scopes for ${editingAdmin?.email || ''}`}
        description="Select the least-privilege scopes this administrator needs."
        consequence={
          grantingSuperAdmin
            ? 'Granting super_admin triggers the two-person rule and requires approval by another Super Admin.'
            : 'Scope changes take effect on the user’s next request and are recorded in the audit log.'
        }
        confirmLabel={grantingSuperAdmin ? 'Submit for Approval' : 'Save Scopes'}
        destructive={grantingSuperAdmin}
        extraContent={
          <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
            {ALL_ADMIN_SCOPES.map((sc) => (
              <label
                key={sc}
                className="flex items-start gap-2.5 p-2 rounded-[8px] border border-[var(--border)] bg-[#FAF8F5] cursor-pointer text-xs"
              >
                <input
                  type="checkbox"
                  checked={draftScopes.includes(sc)}
                  onChange={() => toggleDraftScope(sc)}
                  className="mt-0.5"
                />
                <div>
                  <p className="font-semibold text-ink-900">{SCOPE_META[sc].label}</p>
                  <p className="text-[11px] text-[var(--text-2)]">{SCOPE_META[sc].description}</p>
                </div>
              </label>
            ))}
          </div>
        }
        onConfirm={async (reason) => {
          if (!editingAdmin) return;
          const res = await adminApi.setAdminScopes(editingAdmin.id, draftScopes, reason);
          if ('pending_change_id' in res) {
            setPendingId(res.pending_change_id);
            setToast({ type: 'success', msg: 'Submitted for second-admin approval.' });
          } else {
            setToast({ type: 'success', msg: 'Administrator scopes updated.' });
            await adminsQuery.refetch();
          }
        }}
      />
    </div>
  );
};
