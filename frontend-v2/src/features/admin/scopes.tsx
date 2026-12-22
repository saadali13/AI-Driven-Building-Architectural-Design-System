import React from 'react';
import { ShieldAlert } from 'lucide-react';
import { Card } from '../../design-system';
import { SCOPE_META, hasScope, useAdminScopes, type AdminScope } from './scopeUtils';

export const ScopeRequiredState: React.FC<{ scope: AdminScope | AdminScope[] }> = ({ scope }) => {
  const primary = Array.isArray(scope) ? scope[0] : scope;
  const label = SCOPE_META[primary]?.label || primary;

  return (
    <Card
      padding="lg"
      className="rounded-[12px] border-[var(--border)] bg-white max-w-xl mx-auto text-center space-y-3 my-8"
    >
      <div className="mx-auto h-11 w-11 rounded-full bg-[#F6E7DD] text-[var(--accent)] flex items-center justify-center">
        <ShieldAlert className="h-5 w-5" aria-hidden="true" />
      </div>
      <div className="space-y-1">
        <h2 className="text-sm font-bold text-ink-900">Permission required</h2>
        <p className="text-xs text-[var(--text-2)] leading-relaxed">
          Your admin account does not have the <em>{label}</em> permission. Ask a Super Admin.
        </p>
      </div>
    </Card>
  );
};

export const RequireScope: React.FC<{
  scope: AdminScope | AdminScope[];
  children: React.ReactNode;
}> = ({ scope, children }) => {
  const scopes = useAdminScopes();
  if (!hasScope(scopes, scope)) {
    return <ScopeRequiredState scope={scope} />;
  }
  return <>{children}</>;
};
